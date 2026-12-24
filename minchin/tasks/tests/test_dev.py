# Copyright (c) 2026 MinchinWeb
"""Tests for the shared development tasks."""

from __future__ import annotations

import sys
from types import SimpleNamespace

from invoke import Collection, Context
import pytest

from minchin.tasks import dev as tasks
from minchin.text import Answers


class RecordingContext(Context):
    """Stands in for an Invoke context and records the commands it is given."""

    def __init__(self, ok=True, stderr=""):
        super().__init__()
        self.commands = []
        self.ok = ok
        self.stderr = stderr

    def run(self, command, **kwargs):
        self.commands.append((command, kwargs))
        return SimpleNamespace(ok=self.ok, stderr=self.stderr)


def run_task(task):
    ctx = RecordingContext()
    task(ctx, skip_header=False)
    return ctx.commands


@pytest.fixture
def project(tmp_path, monkeypatch):
    """Run the test from an empty project folder."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def write_config(folder, name="pyproject.toml", contents="[tool.ruff]\n"):
    (folder / name).write_text(contents, encoding="utf-8")


@pytest.fixture
def isort(monkeypatch):
    """A stand-in `isort` module; returns the list of files it was asked to sort."""
    sorted_files = []
    monkeypatch.setitem(sys.modules, "isort", SimpleNamespace(file=sorted_files.append))
    return sorted_files


@pytest.fixture
def prompting(monkeypatch):
    """Set the answer to the ruff-failed prompt (default: continue)."""

    def answer(value):
        monkeypatch.setattr(tasks, "query_yes_quit", lambda *args, **kwargs: value)

    answer(Answers.YES)
    return answer


def test_update_and_upgrade_mirror_apt():
    assert run_task(tasks.update)[0][0] == "uv lock --upgrade"
    assert run_task(tasks.upgrade)[0][0] == "uv sync"


def test_upgrade_passes_extras_through_to_uv_sync():
    ctx = RecordingContext()
    tasks.upgrade(ctx, extra=["docs", "dev"], skip_header=True)
    assert ctx.commands[0][0] == "uv sync --extra docs --extra dev"


def test_upgrade_all_maps_to_all_extras_for_uv():
    ctx = RecordingContext()
    tasks.upgrade(ctx, all_=True, skip_header=True)
    assert ctx.commands[0][0] == "uv sync --all-extras"


def test_upgrade_falls_back_to_configured_default_extras():
    ctx = RecordingContext()
    ctx.config.minchin_tasks = {"dependency_extras": ["docs", "dev"]}
    tasks.upgrade(ctx, skip_header=True)
    assert ctx.commands[0][0] == "uv sync --extra docs --extra dev"


def test_configured_default_extras_may_be_a_bare_string():
    ctx = RecordingContext()
    ctx.config.minchin_tasks = {"dependency_extras": "docs"}
    tasks.upgrade(ctx, skip_header=True)
    assert ctx.commands[0][0] == "uv sync --extra docs"


def test_cli_extras_win_over_configured_defaults():
    ctx = RecordingContext()
    ctx.config.minchin_tasks = {"dependency_extras": ["docs"]}
    tasks.upgrade(ctx, extra=["tools"], skip_header=True)
    assert ctx.commands[0][0] == "uv sync --extra tools"


def _pip_tools_project(tmp_path, monkeypatch, *names, compiled=True):
    """Make a pip-tools project in `tmp_path`, with `requirements-NAME.in` sets."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".requirements").mkdir()
    for name in names:
        source = tmp_path / ".requirements" / f"requirements-{name}.in"
        source.touch()
        if compiled:
            source.with_suffix(".txt").touch()


def test_pip_tools_upgrade_syncs_only_main_file_by_default(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base", "dev")
    ctx = RecordingContext()
    tasks.upgrade(ctx, skip_header=True)
    assert (
        ctx.commands[0][0]
        == "python -m piptools sync .requirements/requirements-base.txt"
    )


def test_pip_tools_extra_adds_that_requirements_set(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base", "dev", "docs")
    ctx = RecordingContext()
    tasks.upgrade(ctx, extra=["dev"], skip_header=True)
    assert ctx.commands[0][0] == (
        "python -m piptools sync "
        ".requirements/requirements-base.txt .requirements/requirements-dev.txt"
    )


def test_pip_tools_falls_back_to_configured_default_extras(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base", "dev", "docs")
    ctx = RecordingContext()
    ctx.config.minchin_tasks = {"dependency_extras": ["dev"]}
    tasks.upgrade(ctx, skip_header=True)
    assert ctx.commands[0][0] == (
        "python -m piptools sync "
        ".requirements/requirements-base.txt .requirements/requirements-dev.txt"
    )


def test_pip_tools_cli_extras_win_over_configured_defaults(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base", "dev", "docs")
    ctx = RecordingContext()
    ctx.config.minchin_tasks = {"dependency_extras": ["dev"]}
    tasks.upgrade(ctx, extra=["docs"], skip_header=True)
    assert ctx.commands[0][0] == (
        "python -m piptools sync "
        ".requirements/requirements-base.txt .requirements/requirements-docs.txt"
    )


def test_pip_tools_all_syncs_every_compiled_file(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base", "dev", "docs")
    ctx = RecordingContext()
    tasks.upgrade(ctx, all_=True, skip_header=True)
    assert ctx.commands[0][0] == (
        "python -m piptools sync "
        ".requirements/requirements-base.txt "
        ".requirements/requirements-dev.txt "
        ".requirements/requirements-docs.txt"
    )


def test_pip_tools_all_ignores_extra(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base", "dev")
    ctx = RecordingContext()
    tasks.upgrade(ctx, all_=True, extra=["dev"], skip_header=True)
    assert ctx.commands[0][0] == (
        "python -m piptools sync "
        ".requirements/requirements-base.txt .requirements/requirements-dev.txt"
    )


def test_pip_tools_dry_run_is_passed_to_sync(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base")
    ctx = RecordingContext()
    tasks.upgrade(ctx, dry_run=True, skip_header=True)
    assert ctx.commands[0][0] == (
        "python -m piptools sync --dry-run .requirements/requirements-base.txt"
    )


def test_pip_tools_repeated_extra_is_synced_once(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base", "dev")
    ctx = RecordingContext()
    tasks.upgrade(ctx, extra=["dev", "dev"], skip_header=True)
    assert ctx.commands[0][0] == (
        "python -m piptools sync "
        ".requirements/requirements-base.txt .requirements/requirements-dev.txt"
    )


def test_pip_tools_root_requirements_in_is_the_main_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "requirements.in").touch()
    (tmp_path / "requirements.txt").touch()
    ctx = RecordingContext()
    tasks.upgrade(ctx, skip_header=True)
    assert ctx.commands[0][0] == "python -m piptools sync requirements.txt"


def test_pip_tools_unknown_extra_is_rejected(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base", "dev")
    ctx = RecordingContext()
    with pytest.raises(SystemExit, match="No compiled requirements for: docs"):
        tasks.upgrade(ctx, extra=["docs"], skip_header=True)
    assert ctx.commands == []


def test_pip_tools_without_compiled_files_is_rejected(tmp_path, monkeypatch):
    _pip_tools_project(tmp_path, monkeypatch, "base", compiled=False)
    ctx = RecordingContext()
    with pytest.raises(SystemExit, match=r"No `uv\.lock` or compiled pip-tools"):
        tasks.upgrade(ctx, skip_header=True)
    assert ctx.commands == []


def test_test_runs_pytest_by_default():
    assert run_task(tasks.test)[0][0] == "uv run pytest --color=yes"


def test_test_passes_extra_args_through():
    ctx = RecordingContext()
    tasks.test(ctx, skip_header=True, args="-rs")
    assert ctx.commands[0][0] == "uv run pytest --color=yes -rs"


def test_test_command_is_configurable():
    ctx = RecordingContext()
    ctx.config.minchin_tasks = {"test_command": "battlestation test app --noinput"}
    tasks.test(ctx, skip_header=True)
    assert ctx.commands[0][0] == "battlestation test app --noinput"


def test_lint_changes_nothing_and_checks_pyproject(project):
    write_config(project)  # ruff, without `[tool.black]`
    commands = [c for c, _ in run_task(tasks.lint)]
    assert commands == [
        "uv run ruff check",
        "uv run ruff format --check",
        "uv run validate-pyproject pyproject.toml",
        "uv run taplo format --colors always --check pyproject.toml",
    ]


def test_format_still_formats_when_lint_fixes_fail(project):
    write_config(project)  # ruff, without `[tool.black]`
    commands = run_task(tasks.format_code)
    assert commands[0][0].rstrip() == "uv run ruff check --fix"
    assert commands[0][1]["warn"] is True
    assert [c for c, _ in commands[1:]] == [
        "uv run ruff format",
        "uv run taplo format --colors always pyproject.toml",
    ]


BLACK_PROJECT = "[tool.black]\n[tool.isort]\n[tool.ruff.lint]\n"


def test_black_project_lint_checks_each_tool(project):
    write_config(project, contents=BLACK_PROJECT)
    (project / "uv.lock").write_text("", encoding="utf-8")
    commands = [c for c, _ in run_task(tasks.lint)]
    assert commands == [
        "uv run isort --check-only .",
        "uv run black --check .",
        "uv run ruff check",
        "uv run validate-pyproject pyproject.toml",
        "uv run taplo format --colors always --check pyproject.toml",
    ]


def test_black_project_format_runs_ruff_then_isort_then_black(project):
    write_config(project, contents=BLACK_PROJECT)
    (project / "uv.lock").write_text("", encoding="utf-8")
    commands = run_task(tasks.format_code)
    assert commands[0][0].rstrip() == "uv run ruff check --fix"
    assert commands[0][1]["warn"] is True
    assert [c for c, _ in commands[1:]] == [
        "uv run isort .",
        "uv run black .",
        "uv run taplo format --colors always pyproject.toml",
    ]


def test_black_project_without_ruff_or_uv(project):
    write_config(project, contents="[tool.black]\n[tool.isort]\n")
    assert [c for c, _ in run_task(tasks.format_code)] == ["isort .", "black ."]
    assert [c for c, _ in run_task(tasks.lint)] == [
        "isort --check-only .",
        "black --check .",
    ]


def test_task_names_match_the_documented_commands():
    names = set(Collection.from_module(tasks).task_names)
    assert names == {"check", "format", "lint", "test", "update", "upgrade"}


def test_check_runs_lint_then_test():
    assert [t.__name__ for t in tasks.check.pre] == ["lint", "test"]


@pytest.mark.parametrize("contents", ("[tool.ruff]\n", "[tool.ruff.lint]\n"))
def test_ruff_counts_as_configured(project, contents):
    write_config(project, contents=contents)
    assert tasks._ruff_configured() is True


@pytest.mark.parametrize(
    "contents",
    ("# [tool.ruff]\n", "[tool.black]\n[tool.isort]\n"),
)
def test_ruff_counts_as_unconfigured(project, contents):
    write_config(project, contents=contents)
    assert tasks._ruff_configured() is False


@pytest.mark.parametrize("name", ("ruff.toml", ".ruff.toml"))
def test_standalone_toml_counts_as_configured(project, name):
    (project / name).write_text("", encoding="utf-8")
    assert tasks._ruff_configured() is True


def test_nothing_to_detect_without_any_config_file(project):
    assert tasks._ruff_configured() is False


def test_auto_sorts_with_ruff_when_configured(project, isort):
    write_config(project)
    ctx = RecordingContext()
    tasks.sort_imports(ctx, ["a.py", "b.py"])
    command = ctx.commands[0][0]  # a string: Invoke hands it to a shell
    assert "-m ruff" in command  # `python -m ruff`, not the bare command
    assert command.endswith("ruff check --select I --fix a.py b.py")
    assert ctx.commands[0][1]["warn"] is True
    assert isort == []


@pytest.mark.parametrize(
    ("name", "contents"),
    (
        ("pyproject.toml", BLACK_PROJECT),
        ("pyproject.toml", "[tool.ruff]\n[tool.isort]\n"),
        (".isort.cfg", "[settings]\n"),
    ),
)
def test_auto_prefers_isort_when_configured(project, isort, name, contents):
    write_config(project)  # ruff is configured too
    write_config(project, name=name, contents=contents)
    ctx = RecordingContext()
    tasks.sort_imports(ctx, ["a.py"])
    assert isort == ["a.py"]
    assert ctx.commands == []


def test_auto_sorts_with_isort_otherwise(project, isort):
    ctx = RecordingContext()
    tasks.sort_imports(ctx, ["a.py"])
    assert isort == ["a.py"]
    assert ctx.commands == []


def test_a_chosen_tool_skips_detection(project, isort):
    """A project can force isort even after moving to ruff."""
    write_config(project)
    tasks.sort_imports(RecordingContext(), ["a.py"], import_sorter="isort")
    assert isort == ["a.py"]


def test_config_forces_the_import_sorter(project, isort):
    """`minchin_tasks.import_sorter` applies when no argument is given."""
    write_config(project)  # `auto` would have picked ruff here
    ctx = RecordingContext()
    ctx.config.minchin_tasks = {"import_sorter": "isort"}
    tasks.sort_imports(ctx, ["a.py"])
    assert isort == ["a.py"]
    assert ctx.commands == []


def test_argument_overrides_config_import_sorter(project, isort):
    write_config(project)
    ctx = RecordingContext()
    ctx.config.minchin_tasks = {"import_sorter": "isort"}
    tasks.sort_imports(ctx, ["a.py"], import_sorter="ruff")
    assert isort == []
    assert "-m ruff" in ctx.commands[0][0]


def test_the_chosen_tool_is_matched_loosely(project):
    """No detection, case or padding ignored."""
    ctx = RecordingContext()
    tasks.sort_imports(
        ctx, ["a.py"], import_sorter=" RuFF "
    )  # no config needed for this
    assert "-m ruff" in ctx.commands[0][0]
    assert ctx.commands[0][0].endswith("ruff check --select I --fix a.py")


def test_an_unknown_tool_warns_and_falls_back(project, capsys):
    write_config(project)  # `auto` would have picked ruff here
    ctx = RecordingContext()
    tasks.sort_imports(ctx, ["a.py"], import_sorter="black")
    assert "Unknown import sorter `black`" in capsys.readouterr().out
    assert "-m ruff" in ctx.commands[0][0]  # fell back to `auto`: ruff


def test_failing_ruff_asks_before_stopping(project, prompting):
    write_config(project)
    prompting(Answers.QUIT)
    ctx = RecordingContext(ok=False, stderr="I001 Sorted imports found")
    with pytest.raises(SystemExit):
        tasks.sort_imports(ctx, ["a.py"])


def test_failing_ruff_carries_on_when_asked_to(project, prompting):
    write_config(project)
    ctx = RecordingContext(ok=False, stderr="I001 Sorted imports found")
    tasks.sort_imports(ctx, ["a.py"])  # no prompt answer given: continue


def test_ruff_that_could_not_be_run_is_reported(project):
    write_config(project)
    ctx = RecordingContext(ok=False, stderr="No module named 'ruff'")
    with pytest.raises(SystemExit, match="pip install ruff"):
        tasks.sort_imports(ctx, ["a.py"])


def test_missing_isort_is_reported(project, monkeypatch):
    # a `None` entry in `sys.modules` halts the import, as an uninstalled package does
    monkeypatch.setitem(sys.modules, "isort", None)
    with pytest.raises(SystemExit, match="pip install isort"):
        tasks.sort_imports(RecordingContext(), ["a.py"])
