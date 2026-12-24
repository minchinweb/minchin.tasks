# Copyright (c) 2026 William Minchin
"""Tests for reading Invoke's configuration from `pyproject.toml`."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import pytest

TASKS_PY = """\
from invoke import task
from minchin.tasks import namespace

@task
def show(ctx):
    print("command:", ctx.config.get("minchin_tasks", {}).get("test_command"))
    print("docs:", ctx.config.get("releaser", {}).get("docs"))

ns = namespace(__name__)
"""

PYPROJECT = """\
[tool.invoke.minchin_tasks]
test_command = "from pyproject – ✓"

[tool.invoke.releaser]
docs = "none"
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A project whose `tasks.py` uses the loader."""
    (tmp_path / "tasks.py").write_text(TASKS_PY, encoding="utf-8")
    return tmp_path


def run_invoke(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the real `invoke` command, as that is what loads `tasks.py`."""
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "invoke", *args],
        cwd=cwd,
        capture_output=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr
    return result


def invoke(cwd: Path, *args: str) -> str:
    """Run `invoke`, for what it prints to stdout."""
    return run_invoke(cwd, *args).stdout


def test_reads_pyproject(project):
    (project / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    output = invoke(project, "show")
    assert "command: from pyproject – ✓" in output
    assert "docs: none" in output


def test_configures_invoke_itself(project):
    (project / "pyproject.toml").write_text(
        "[tool.invoke.run]\necho = true\n", encoding="utf-8"
    )
    (project / "tasks.py").write_text(
        TASKS_PY.replace(
            '    print("docs:"', '    ctx.run("echo hi")\n    print("docs:"'
        ),
        encoding="utf-8",
    )
    assert "echo hi" in invoke(project, "show")


def test_found_from_a_subfolder(project):
    (project / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    subfolder = project / "docs"
    subfolder.mkdir()
    assert "docs: none" in invoke(subfolder, "show")


def test_invoke_yaml_wins_and_the_rest_is_merged(project):
    (project / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (project / "invoke.yaml").write_text(
        "minchin_tasks:\n  test_command: from yaml\n", encoding="utf-8"
    )
    output = invoke(project, "show")
    assert "command: from yaml" in output
    assert "docs: none" in output


@pytest.mark.parametrize("pyproject", [None, "", "[tool.black]\nline-length = 88\n"])
def test_nothing_configured(project, pyproject):
    if pyproject is not None:
        (project / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    assert "command: None" in invoke(project, "show")


@pytest.mark.parametrize("filename", ["invoke.yaml", "invoke.yml"])
def test_warns_about_settings_left_in_yaml(project, filename):
    (project / filename).write_text(
        "releaser:\n  docs: none\ntasks:\n  dedupe: true\nother:\n  key: 1\n",
        encoding="utf-8",
    )
    result = run_invoke(project, "show")
    assert f"[WARN] `{filename}` still sets `releaser`, `other`" in result.stderr
    assert "WARN" not in result.stdout


def test_warning_can_be_turned_off(project):
    (project / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (project / "invoke.yaml").write_text("releaser:\n  docs: none\n", encoding="utf-8")
    (project / "tasks.py").write_text(
        TASKS_PY.replace(
            "namespace(__name__)", "namespace(__name__, prefer_pyproject=False)"
        ),
        encoding="utf-8",
    )
    result = run_invoke(project, "show")
    assert "WARN" not in result.stderr
    assert "docs: none" in result.stdout


@pytest.mark.parametrize("contents", [None, "", "tasks:\n  dedupe: true\n"])
def test_no_warning_with_nothing_to_move(project, contents):
    (project / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    if contents is not None:
        (project / "invoke.yaml").write_text(contents, encoding="utf-8")
    assert "WARN" not in run_invoke(project, "show").stderr


def test_lists_the_tasks(project):
    output = invoke(project, "--list")
    assert "show" in output
    assert "namespace" not in output
