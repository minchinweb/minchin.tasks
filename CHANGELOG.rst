Changelog
=========

- :feature:`2` pass ``--extra`` / ``--all-extras`` through to ``uv sync``, with
  defaults from ``minchin_tasks.extras`` in ``invoke.yaml``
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
