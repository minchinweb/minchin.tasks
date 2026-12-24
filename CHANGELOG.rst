Changelog
=========

- :release:`1.3.0 <2026-12-23>`
- :feature:`2` pass ``--extra`` / ``--all-extras`` to ``upgrade``, with
  defaults from the configuration key ``minchin_tasks.dependency_extras``.
  Works with both ``pip-tools`` and ``uv`` projects.
- :feature:`-` pass extra arguments to the test command, e.g.
  ``invoke test --args=-q``
- :feature:`4` add ``namespace()`` to allow Invoke configuration in
  ``pyproject.toml`` and convert this project to match
- :support:`-` defaults to ``isort`` for import sorting and ``black`` for code
  formatting, with ``ruff`` only applied for configured rules. Use an explicity
  set import sorter with the configuration key ``minchin_tasks.import_sorter``.
  c.f. `minchin.releaser Issue #42`_
- :release:`1.2.0 <2026-10-22>`
- :feature:`1` allow a custom test command via ``minchin_tasks.test_command``
  in ``invoke.yaml``
- :release:`1.1.1 <2026-10-22>`
- :bug:`-` pass through color output for ``uv``
- :release:`1.1.1 <2026-10-21>`
- :bug:`-` pass through UTF-8 (i.e. Unicode)
- :release:`1.1.0 <2026-10-21>`
- :feature:`-` add start of ``pelican`` set with ``build``
- :bug:`- major` pass through color output
- :release:`1.0.0 <2026-10-21>`
- :feature:`-` First pass! Includes ``check`` (i.e. lint + format), ``lint``
  (don't change anything, just check), ``format`` (fix formatting issues),
  ``update`` (dependencies), ``upgrade`` (install updated dependency list), and
  ``test``.

.. _minchin.releaser Issue #42: https://github.com/minchinweb/minchin.releaser/issues/42
