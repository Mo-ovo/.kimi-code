---
name: start
description: Start or resume an evidence-bound RedTeam DD case, or verify the installed plugin.
---

If the arguments are exactly `self-check`:

1. Resolve the plugin root as the parent of the parent of this `SKILL.md` directory.
2. Run `<plugin-root>/scripts/check.py` with Python, then run `<plugin-root>/scripts/harness-check.py`.
3. Return both JSON outputs verbatim in that order. These checks use temporary directories and must not create or modify project state.

For every other request, explain that version 0.2.0 provides the deterministic harness and that case execution will be enabled by the workflow in a subsequent release.
