"""Tests for the shared development tasks."""

from __future__ import annotations

from invoke import Collection, Context
import pytest

from minchin.tasks import dev as tasks


class RecordingContext(Context):
    """Stands in for an Invoke context and records the commands it is given."""

    def __init__(self):
        super().__init__()
        self.commands = []

    def run(self, command, **kwargs):
        self.commands.append((command, kwargs))


def run_task(task):
    ctx = RecordingContext()
    task(ctx, skip_header=False)
    return ctx.commands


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
