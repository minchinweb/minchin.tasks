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

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

__all__ = ["namespace"]


def namespace(module_name: str) -> Collection:
    """Shadows Invoke's collector, to allow configuration via `pyproject.toml`.

    Works on Invoke tasks (i.e. in `tasks.py`), but not for Invoke own
    configuration. Defers to `invoke.yaml` (by key) if present.

    Args:
        module_name: The calling module, i.e. `__name__`.

    Returns:
        The collection; Invoke looks for it under the name `ns`.
    """
    module = sys.modules[module_name]
    collection = Collection.from_module(module)
    pyproject = Path(module.__file__).with_name("pyproject.toml")
    if pyproject.is_file():
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        collection.configure(data.get("tool", {}).get("invoke", {}))
    return collection
