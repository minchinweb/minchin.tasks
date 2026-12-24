# Copyright (c) 2026 William Minchin
"""Read Invoke's configuration from `pyproject.toml`.

To use this::

    # tasks.py

    from minchin.tasks import namespace

    ns = namespace(__name__)
"""

from __future__ import annotations

from pathlib import Path
import sys

from invoke.collection import Collection
from invoke.util import yaml

from minchin.text import warn

try:
    import tomllib
except ImportError:  # Python < 3.11
    import tomli as tomllib

__all__ = ["namespace"]


def _warn_about_yaml(folder: Path) -> None:
    """Warn if the project's `invoke.yaml` still has settings to move.

    That is all of them, except Invoke's own `tasks`: it reads those too early
    for them to work from `pyproject.toml`.
    """
    for filename in ("invoke.yaml", "invoke.yml"):
        path = folder / filename
        if path.is_file():
            break  # Invoke only reads the first one it finds
    else:
        return
    # only the key names matter here, so don't fail on an odd encoding
    data = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace"))
    if not isinstance(data, dict):
        return
    if found := [f"`{key}`" for key in data if key != "tasks"]:
        # stderr, to keep it out of e.g. `invoke --list --list-format=json`
        warn(
            f"`{filename}` still sets {', '.join(found)}; suggest "
            "moving to under `[tool.invoke]` in overriding "
            '"pyproject.toml".',
            file=sys.stderr,
        )


def namespace(module_name: str, prefer_pyproject: bool = True) -> Collection:
    """Shadows Invoke's collector, to allow configuration via `pyproject.toml`.

    Works on Invoke tasks (i.e. in `tasks.py`), but not for Invoke's own
    configuration. Keys in `invoke.yaml` (if present) still win over it;
    `prefer_pyproject=False` only silences the warning about them.

    Args:
        module_name: The calling module, i.e. `__name__`.
        prefer_pyproject: Warn about settings left in `invoke.yaml`.

    Returns:
        The collection; Invoke looks for it under the name `ns`.
    """
    module = sys.modules[module_name]
    collection = Collection.from_module(module)
    folder = Path(module.__file__).parent
    if prefer_pyproject:
        _warn_about_yaml(folder)
    pyproject = folder / "pyproject.toml"
    if pyproject.is_file():
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        collection.configure(data.get("tool", {}).get("invoke", {}))
    return collection
