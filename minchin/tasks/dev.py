"""Common development tasks (lint, format, test, ...) to use from `invoke`.

Uses ``uv run`` under the hood by default, or ``pip-tools`` on "legacy" setups.
"""

from __future__ import annotations

from pathlib import Path
import re
import shlex
import subprocess
import sys
import textwrap

import colorama
from invoke.tasks import task

try:
    from minchin.text import Answers, get_terminal_size, query_yes_quit, title
except ImportError:  # vendored as `_vendor/text.py` next to this module
    from ..text import Answers, get_terminal_size, query_yes_quit, title

from ._run import utf8_run
from .constants import RESET_COLOR, WARNING_COLOR

__all__ = ["check", "format_code", "lint", "sort_imports", "test", "update", "upgrade"]

DEFAULT_TEST_COMMAND = "pytest"


def _uses_uv() -> bool:
    # A `uv.lock` implies the project is managed by uv
    return Path("uv.lock").is_file()


def _pip_tools_inputs() -> list[Path]:
    # look for `.in` files in both `.requirements/*.in` or the repo root `*.in`
    found = [*Path(".requirements").glob("*.in"), *Path().glob("*.in")]
    # blacklist `MANIFEST.in` as a setuptools file
    return sorted(p for p in found if p.name.lower() != "manifest.in")


def _compiled_requirements() -> dict[str, Path]:
    """Get a list of the requirement files.

    `requirements-base.in` is assumed to the "main" one.
    """
    found = {}
    for path in _pip_tools_inputs():
        compiled = path.with_suffix(".txt")
        if not compiled.is_file():
            continue
        name = compiled.stem.removeprefix("requirements").lstrip("-_")
        if name in ("", "base"):
            name = "main"
        found[name] = compiled
    return found


def _uses_black() -> bool:
    # Black/isort config in `pyproject.toml` without a ruff config
    pyproject = Path("pyproject.toml")
    if not pyproject.is_file():
        return False
    text = pyproject.read_text(encoding="utf-8")
    legacy = "[tool.black]" in text or "[tool.isort]" in text
    return legacy and "[tool.ruff" not in text


def _run_prefix() -> str:
    # run uv projects using `uv`
    return "uv run " if _uses_uv() else ""


def _ruff_configured() -> bool:
    """Is ruff configured for this project?"""
    if any(Path(name).is_file() for name in ("ruff.toml", ".ruff.toml")):
        return True
    pyproject = Path("pyproject.toml")
    if not pyproject.is_file():
        return False
    text = pyproject.read_text(encoding="utf-8")
    # The same style of check as `_uses_black()` above, but anchored to the start
    # of a line so that a commented-out table doesn't count; parsing properly
    # would need `tomllib` (Python 3.11+), which this package does not require
    return re.search(r"^\s*\[tool\.ruff", text, flags=re.MULTILINE) is not None


def _warn(message: str) -> None:
    """Print a `[WARN]` message, wrapped to the terminal."""
    print(
        textwrap.fill(
            f"[{WARNING_COLOR}WARN{RESET_COLOR}] {message}",
            width=get_terminal_size().columns - 1,
            subsequent_indent=" " * 7,
        )
    )


SORTERS = ("auto", "isort", "ruff")


def sort_imports(ctx, paths, *, sorter: str = "auto", color: bool = True) -> None:
    """Sort the imports in these files with ruff when configured, else isort.

    Exactly one of the two tools runs, and only on import blocks: no other code
    is reformatted here. `sorter` forces a tool ("auto" picks by configuration);
    an unknown value warns and behaves as "auto".
    """
    if (candidate := str(sorter).strip().lower()) in SORTERS:
        sorter = candidate
    else:
        _warn(
            f"Unknown import-sort tool `{sorter}`; valid values are "
            f"{', '.join(SORTERS)}. Falling back to `auto`."
        )
        sorter = "auto"

    if sorter == "auto":
        sorter = "ruff" if _ruff_configured() else "isort"

    if sorter == "ruff":
        # `python -m ruff` rather than the bare command: it only needs ruff
        # importable by this interpreter. `--select I` sorts imports while still
        # honouring the project's ruff configuration (`[tool.ruff.lint.isort]`,
        # excludes, per-file ignores).
        # Invoke hands its command to a shell, so it has to be a string; quote it
        # for that shell, or a path containing spaces is split up and nothing gets
        # sorted (a plain join fails outright on Windows' `cmd.exe`).
        argv = [sys.executable, "-m", "ruff", "check", "--select", "I", "--fix", *paths]
        command = (
            subprocess.list2cmdline(argv)
            if sys.platform == "win32"
            else shlex.join(argv)
        )
        result = utf8_run(
            ctx,
            command,
            env={"FORCE_COLOR": "1"} if color else {},  # works for ruff
            pty=False,
            warn=True,
        )
        if not result.ok:
            if "No module named" in (result.stderr or ""):
                raise SystemExit(
                    "`ruff` is configured for this project but could not be "
                    "imported; run `pip install ruff`"
                )
            _warn("ruff reported errors while sorting imports.")
            ans = query_yes_quit(" " * 7 + "Continue anyway or quit?", default="quit")
            if ans == Answers.QUIT:
                sys.exit(1)
        return

    try:
        import isort
    except ImportError as error:
        raise SystemExit(
            f"`isort` could not be imported ({error}); run `pip install isort`, "
            "or configure ruff for this project"
        ) from error
    for path in paths:
        isort.file(path)
        print(".", end="")
    print(" Done!")


@task(help={"color": "Colourize output (disable with `--no-color`)"})
def update(ctx, color=True, skip_header=False):
    """Refresh the requirements with the current versions.

    Rewrites `uv.lock`, or recompiles pip-tools' `.txt`.
    """
    if not skip_header:
        colorama.init()
        title("Update python requirements to latest versions")

    if _uses_uv():
        env = {"FORCE_COLOR": "1"} if color else {}  # for uv

        utf8_run(ctx, "uv lock --upgrade", pty=False, env=env)
        return
    inputs = _pip_tools_inputs()
    if not inputs:
        raise SystemExit("No `uv.lock` or pip-tools `.in` files found.")
    for source in inputs:
        utf8_run(ctx, f"pip-compile --upgrade {source.as_posix()}", pty=False)


@task(
    iterable=["extra"],
    help={
        "extra": "Also install this requirements set, e.g. `dev` ("
        "pip-tools projects only)",
        "all_": "Install every compiled requirements file (pip-tools only)",
        "dry_run": "Show what would change without installing anything",
        "color": "Colourize output (disable with `--no-color`)",
    },
)
def upgrade(ctx, extra=None, all_=False, color=True, dry_run=False, skip_header=False):
    """Install based on the current requiremnts.

    Runs `uv sync`, or `python -m piptools sync` (so we can also upgrade
    pip-tools) on the main compiled pip-tools file plus any sets named with
    `--extra` (or all of them with `--all`).

    Use `--dry-run` to check first.
    """
    if not skip_header:
        colorama.init()
        title(
            "Upgrade python requirements to version specified in "
            "requirements files/uv.lock"
        )

    flag = " --dry-run" if dry_run else ""
    if _uses_uv():
        env = {"FORCE_COLOR": "1"} if color else {}  # for uv

        utf8_run(ctx, f"uv sync{flag}", pty=False, env=env)
        return
    available = _compiled_requirements()
    if not available:
        raise SystemExit("No `uv.lock` or compiled pip-tools `.txt` files found.")
    names = list(available) if all_ else ["main", *(extra or [])]
    unknown = [n for n in names if n not in available]
    if unknown:
        raise SystemExit(
            f"No compiled requirements for: {', '.join(unknown)}. "
            f"Available: {', '.join(available)}."
        )
    # pip-sync wants each file once; keep the order given
    files = dict.fromkeys(available[n].as_posix() for n in names)
    utf8_run(ctx, f"python -m piptools sync{flag} {' '.join(files)}", pty=False)


@task(help={"color": "Colourize output (disable with `--no-color`)"})
def lint(ctx, color=True, skip_header=False):
    """Check code, formatting and `pyproject.toml`."""
    if not skip_header:
        colorama.init()
        title("Check code formatting")

    prefix = _run_prefix()
    if _uses_black():
        utf8_run(ctx, f"{prefix}black --check .", pty=False)
        utf8_run(ctx, f"{prefix}isort --check-only .", pty=False)
        print(
            "WARNING: pyproject.toml was not checked (validate-pyproject and "
            "taplo only run for ruff projects); review it by hand.",
            file=sys.stderr,
        )
        return

    # pass color through
    env = {"FORCE_COLOR": "1"} if color else {}  # works for ruff
    taplo_color_cli = " --colors always" if color else " --colors never"

    utf8_run(ctx, "uv run ruff check", pty=False, env=env)
    utf8_run(ctx, "uv run ruff format --check", pty=False, env=env)
    utf8_run(ctx, "uv run validate-pyproject pyproject.toml", pty=False)
    utf8_run(
        ctx, f"uv run taplo format{taplo_color_cli} --check pyproject.toml", pty=False
    )


# named `format_code` so it doesn't shadow the builtin (ruff rule `A`)
@task(
    name="format",
    help={
        "unsafe_fixes": "Apply `ruff`'s unsafe fixes",
        "color": "Colourize output (disable with `--no-color`)",
    },
)
def format_code(ctx, unsafe_fixes=False, color=True, skip_header=False):
    """Apply safe lint fixes, import sorting and formatting (code and TOML)."""
    if not skip_header:
        colorama.init()
        title("Fix code formatting")

    if _uses_black():
        prefix = _run_prefix()
        utf8_run(ctx, f"{prefix}isort .", pty=False)
        utf8_run(ctx, f"{prefix}black .", pty=False)
        return

    # unfixable problems exit non-zero; still format, `lint` reports them
    unsafe_fixes_cli = "--unsafe-fixes" if unsafe_fixes else ""
    # pass color through
    env = {"FORCE_COLOR": "1"} if color else {}  # works for ruff
    taplo_color_cli = "--colors always" if color else "--colors never"

    utf8_run(
        ctx,
        f"uv run ruff check --fix {unsafe_fixes_cli}",
        pty=False,
        warn=True,
        env=env,
    )
    utf8_run(ctx, "uv run ruff format", pty=False, env=env)
    utf8_run(ctx, f"uv run taplo format {taplo_color_cli} pyproject.toml", pty=False)


@task(help={"color": "Colourize output (disable with `--no-color`)"})
def test(ctx, color=True, skip_header=False):
    """Run the test suite.

    Runs `pytest`, unless `tasks.test_command` is set (e.g. in `invoke.yaml`).
    """
    colorama.init()

    if not skip_header:
        title("Run test suite")

    try:
        command = ctx.minchin_tasks.test_command
    except AttributeError:
        try:
            command = ctx.releaser.test_command
        except AttributeError:
            command = DEFAULT_TEST_COMMAND
        else:
            if command.startswith(("inv ", "invoke ")):
                command = DEFAULT_TEST_COMMAND
                print(
                    "[{}WARN{}] Cannot use `minchin.releaser`'s "  # noqa: UP032
                    "`test_command` as it calls `invoke` (recursion is "
                    "bad...). Defaulting to `{}`, consider setting "
                    "`tasks.test_command`.".format(WARNING_COLOR, RESET_COLOR, command)
                )
    if (
        command is None
        or str(command).lower() == "none"
        or command == DEFAULT_TEST_COMMAND
    ):
        command = (
            f"{_run_prefix()}{DEFAULT_TEST_COMMAND} "
            f"{'--color=yes' if color else '--color=no'}"
        )

    utf8_run(ctx, f"{command}", pty=False)


# can't pass flags to "pre" tasks, so color is on by default
@task(pre=[lint, test])
def check(ctx):
    """lint, formatting and tests.

    Useful for single-run CI runs.
    """
