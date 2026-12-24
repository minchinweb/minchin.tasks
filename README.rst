Minchin.Tasks
=============

Common development tasks (and helper(s)) for use with `Invoke
<https://www.pyinvoke.org/>`_. Defaults to a ``uv`` and ``ruff`` setup, but
should continue to work with ``black``, ``isort``, and ``pip-tools``. Useful
for applying my in-house Python style, see
https://github.com/minchinweb/python-style-guide

In your ``tasks.py`` (import each for clarity)::

    from minchin.tasks import check, format_code, lint, test, update, upgrade  # noqa: F401
    from minchin.tasks import pelican_build  # noqa: F401
    from minchin.tasks import namespace # noqa: F401

    # other invoke tasks

    # after defining your tasks, to allow their configuration to be
    # loaded from `pyproject.toml`
    ns = namespace(__name__)


This gives you:

- ``invoke update`` -- update the defined requirements to the current versions
- ``invoke upgrade`` -- install the locked requirements. Use ``--extra NAME``
  (repeatable) to also include an optional dependency group or use ``--all``.
  Provide a default with the configuration key ``minchin_tasks.dependency_extras``
- ``invoke lint`` -- report only format check, including ``pyproject.toml``
- ``invoke format`` -- fix formatting issues
- ``invoke test`` -- runs ``pytest`` by default, or the command set in
  ``minchin_tasks.test_command`` (see below). A custom command is run as
  written: prefix it with ``uv run`` and add (no) color explicitly if needed.
  If unset, ``releaser.test_command`` is used, unless it starts with ``inv``
  (i.e. *invoke*).
- ``invoke check`` -- ``lint`` and ``test``.
- ``invoke pelican-build`` -- build the local Pelican site


Configuration
-------------

From ``pyproject.toml``, under ``[tool.invoke]`` (recommended)::

  # pyproject.toml

  [tool.invoke.minchin_tasks]
  test_command = "uv run battlestation test app --keepdb --noinput --color=always"


Or from ``invoke.yaml`` (for backwards compatibility)::

  # invoke.yaml

  minchin_tasks:
    test_command: uv run battlestation test app --keepdb --noinput --color=always


Reading ``pyproject.toml`` requires a small helper to ``Invoke``::

  # tasks.py

  from minchin.tasks import namespace

  # define, or import, your tasks

  ns = namespace(__name__, prefer_pyproject=True)

``prefer_pyproject`` is optional, and defaults to ``True``. When on, it will
encourage you to move your task configuration to ``pyproject.toml``. This
doesn't cover Invoke's own configuration. Keys in ``invoke.yaml`` win over
``pyproject.toml``.

Nested settings can be written as dotted keys, e.g. for ``minchin.releaser``::

  # pyproject.toml
  
  [tool.invoke.releaser]
  module_name = "minchin.example"
  extra_packages.test = ["invoke", "setuptools"]


All Configuration Options
+++++++++++++++++++++++++

::

  # pyproject.toml

  [tool.invoke.minchin_tasks]
  # command for `invoke test`, run as written (default: `pytest`)
  test_command = "uv run pytest --cov"
  # extras for `invoke upgrade` when `--extra` isn't given (a string is one extra)
  dependency_extras = ["dev", "docs"]
  # which tool `sort_imports()` uses: "auto", "isort" or "ruff" (default: "auto")
  import_sorter = "isort"

  [tool.invoke.releaser]
  # used by `invoke test` when `minchin_tasks.test_command` is unset
  test_command = "uv run pytest"
