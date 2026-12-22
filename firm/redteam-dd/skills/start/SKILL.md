---
name: start
description: Start or resume an evidence-bound RedTeam DD case, or verify the installed plugin.
---

If the arguments are exactly `self-check`:

1. Resolve the plugin root as the parent of the parent of this `SKILL.md` directory.
2. Run `<plugin-root>/scripts/check.py` with Python.
3. Return its JSON output verbatim and do not create or modify project state.

For every other request, explain that version 0.1.0 is the bootstrap release and that case execution will be enabled by the controller in a subsequent release.
