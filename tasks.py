"""Invoke tasks; run with ``uv run invoke --list``."""

from __future__ import annotations

from minchin.tasks import (  # noqa: F401
    check,
    format_code,
    lint,
    namespace,
    test,
    update,
    upgrade,
)

try:
    from minchin.releaser import make_release  # noqa: F401
except ImportError:
    print("[WARN] minchin.releaser not installed.")

# last, to allow configuration in `pyproject.toml`
ns = namespace(__name__)
