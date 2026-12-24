"""Common development tasks (lint, format, test, ...) to use from `invoke`.

Uses ``uv run`` under the hood by default, or ``pip-tools`` on "legacy" setups.
"""

from __future__ import annotations

from pathlib import Path
import sys

import colorama
from invoke.tasks import task

from minchin.text import title, warn

from ._run import utf8_run
from .constants import RESET_COLOR, WARNING_COLOR

__all__ = ["check", "format_code", "lint", "test", "update", "upgrade"]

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


def _config_setting(ctx, key, default=None):
    """Get a ``minchin_tasks`` setting from the config file (e.g. `invoke.yaml`)."""
    # `Context` proxies its config as attributes, so a section missing from the
    # config file raises rather than returning None; check both levels.
    section = getattr(ctx, "minchin_tasks", None)
    return getattr(section, key, default) if section is not None else default


def _default_extras(ctx) -> list[str]:
    """The configured ``dependency_extras``, as a list (a bare string is one extra)."""
    configured = _config_setting(ctx, "dependency_extras", []) or []
    if isinstance(configured, str):
        configured = [configured]
    return list(configured)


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
        "extra": "Also install this optional dependency (uv) or requirements "
                 "set (pip-tools), e.g. `docs`; repeatable",
        "all_": "Install every extra (uv), or every compiled requirements file "
                "(pip-tools)",
        "dry_run": "Show what would change without installing anything",
        "color": "Colourize output (disable with `--no-color`)",
    },
)
def upgrade(ctx, extra=None, all_=False, color=True, dry_run=False, skip_header=False):
    """Install based on the current requiremnts.

    Runs `uv sync`, or `python -m piptools sync` (so we can also upgrade
    pip-tools) on the main compiled pip-tools file plus any sets named with
    `--extra` (or all of them with `--all`).

    `--extra NAME` allow installing optional dependencies (uv) or requirements
    sets (pip-tools) and `--all` to install every group. Defaults to the
    config key under `minchin_tasks.dependency_extras`.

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

        # `--extra NAME` (repeatable) maps straight onto uv; unknown names are
        # rejected by uv itself. With neither flag, fall back to the configured
        # default extras. `--all-extras` covers every extra and wins over both.
        if all_:
            extras = " --all-extras"
        else:
            names = list(extra or []) or _default_extras(ctx)
            extras = "".join(f" --extra {name}" for name in dict.fromkeys(names))

        utf8_run(ctx, f"uv sync{extras}{flag}", pty=False, env=env)
        return
    available = _compiled_requirements()
    if not available:
        raise SystemExit("No `uv.lock` or compiled pip-tools `.txt` files found.")
    # `--extra` wins over the configured defaults
    names = list(available) if all_ else ["main", *(extra or _default_extras(ctx))]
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


@task(
    help={
        "color": "Colourize output (disable with `--no-color`)",
        "args": "Extra arguments for the test command, e.g. `--args=-q`",
    }
)
def test(ctx, color=True, skip_header=False, args=""):
    """Run the test suite.

    Runs `pytest`, unless `tasks.test_command` is set (e.g. in `invoke.yaml`).
    Extra arguments are appended to whichever command runs.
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
                warn(
                    "Cannot use `minchin.releaser`'s `test_command` "
                    "as it calls `invoke` (recursion is bad...). Defaulting "
                    f"to `{command}`, consider setting `tasks.test_command`."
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
    if args:
        command = f"{command} {args}"

    utf8_run(ctx, f"{command}", pty=False)


# can't pass flags to "pre" tasks, so color is on by default
@task(pre=[lint, test])
def check(ctx):
    """lint, formatting and tests.

    Useful for single-run CI runs.
    """
