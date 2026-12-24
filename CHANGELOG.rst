Changelog
=========

- :feature:`2` pass ``--extra`` / ``--all-extras`` to ``upgrade``, with
  defaults from the configuration key ``minchin_tasks.dependency_extras``.
  Works with both ``pip-tools`` and ``uv`` projects.
- :feature:`-` pass extra arguments to the test command, e.g.
  ``invoke test --args=-rs``
- :feature:`4` add ``namespace()``to allow Invoke
  configuration in ``pyproject.toml`` and convert this project to match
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
