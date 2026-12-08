"""Tests for the shared development tasks."""

from __future__ import annotations

import functools
import sys
from types import ModuleType, SimpleNamespace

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
    """An empty project directory, as the one being sorted."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def isort(monkeypatch):
    """Stand-in for `isort`, so its calls can be told from ruff's."""
    sorted_paths = []

    module = ModuleType("isort")
    module.file = functools.partial(sorted_paths.append)
    monkeypatch.setitem(sys.modules, "isort", module)
    return sorted_paths


@pytest.fixture
def prompting(monkeypatch):
    """Answer any yes/no/quit prompt; `set_answer` decides what it gets."""
    answer = Answers.YES

    def query_yes_quit(question, default="quit"):
        return answer

    monkeypatch.setattr(tasks, "query_yes_quit", query_yes_quit)

    def set_answer(value):
        nonlocal answer
        answer = value

    return set_answer


def write_config(project, name="pyproject.toml", contents="[tool.ruff]\n"):
    """Drop a config file in the project directory being sorted."""
    (project / name).write_text(contents, encoding="utf-8")


def test_update_and_upgrade_mirror_apt():
    assert run_task(tasks.update)[0][0] == "uv lock --upgrade"
    assert run_task(tasks.upgrade)[0][0] == "uv sync"


def test_test_runs_pytest_by_default():
    assert run_task(tasks.test)[0][0] == "uv run pytest --color=yes"


def test_test_command_is_configurable():
    ctx = RecordingContext()
    ctx.config.minchin_tasks = {"test_command": "battlestation test app --noinput"}
    tasks.test(ctx, skip_header=True)
    assert ctx.commands[0][0] == "battlestation test app --noinput"


def test_lint_changes_nothing_and_checks_pyproject():
    commands = [c for c, _ in run_task(tasks.lint)]
    assert commands == [
        "uv run ruff check",
        "uv run ruff format --check",
        "uv run validate-pyproject pyproject.toml",
        "uv run taplo format --colors always --check pyproject.toml",
    ]


def test_format_still_formats_when_lint_fixes_fail():
    commands = run_task(tasks.format_code)
    assert commands[0][0].rstrip() == "uv run ruff check --fix"
    assert commands[0][1]["warn"] is True
    assert [c for c, _ in commands[1:]] == [
        "uv run ruff format",
        "uv run taplo format --colors always pyproject.toml",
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


def test_auto_sorts_with_isort_otherwise(project, isort):
    ctx = RecordingContext()
    tasks.sort_imports(ctx, ["a.py"])
    assert isort == ["a.py"]
    assert ctx.commands == []


def test_a_chosen_tool_skips_detection(project, isort):
    """A project can force isort even after moving to ruff."""
    write_config(project)
    tasks.sort_imports(RecordingContext(), ["a.py"], sorter="isort")
    assert isort == ["a.py"]


def test_the_chosen_tool_is_matched_loosely(project):
    """No detection, case or padding ignored."""
    ctx = RecordingContext()
    tasks.sort_imports(ctx, ["a.py"], sorter=" RuFF ")  # no config needed for this
    assert "-m ruff" in ctx.commands[0][0]
    assert ctx.commands[0][0].endswith("ruff check --select I --fix a.py")


def test_an_unknown_tool_warns_and_falls_back(project, capsys):
    write_config(project)  # `auto` would have picked ruff here
    ctx = RecordingContext()
    tasks.sort_imports(ctx, ["a.py"], sorter="black")
    assert "Unknown import-sort tool `black`" in capsys.readouterr().out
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
