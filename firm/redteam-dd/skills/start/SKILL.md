---
name: start
description: Start or resume an evidence-bound RedTeam DD case, or verify the installed plugin.
---

If the arguments are exactly `self-check`:

1. Resolve the plugin root as the parent of the parent of this `SKILL.md` directory.
2. Run `<plugin-root>/scripts/check.py`, `<plugin-root>/scripts/harness-check.py`, `<plugin-root>/scripts/workflow-check.py`, and `<plugin-root>/scripts/team-check.py` with Python, in that order.
3. Return all four JSON outputs verbatim in that order. These checks use temporary directories and must not create or modify project state.

If the arguments are exactly `replay`:

1. Treat the current working directory as the client project.
2. Run `<plugin-root>/scripts/workflow.py replay --project <current-project>` with Python.
3. Return the controller result and generated report path. Do not dispatch model agents during replay.

If the arguments are `live` or empty:

1. Treat the current working directory as the client project. Run `<plugin-root>/scripts/workflow.py start --project <current-project>` and read the controller result.
2. For `AWAIT_SPECIALISTS`, take every request in requests and dispatch all of them in parallel using each request's agent_type. Each subagent receives its request_path and exact output_path. After they return, submit each result with `workflow.py submit-attack` for CONTRADICTION_HUNTER or `workflow.py submit-specialist --role <role>` for the other roles. Do not dispatch Reviewer until the controller returns AWAIT_REVIEW.
3. For `AWAIT_ATTACK`, dispatch a fresh `redteam-dd-contradiction-hunter` subagent. Give it the attack request_path, bind it to the active request, and require it to write the exact output_path. After it returns, run `workflow.py submit-attack --project <current-project> --artifact <attack-output-path>`.
4. For `AWAIT_REVIEW`, dispatch a fresh `redteam-dd-reviewer` subagent with the review request_path. Require the exact output_path, then run `workflow.py submit-review --project <current-project> --artifact <review-output-path>`.
5. If the controller returns another attack or specialist dispatch after a REVISE decision, continue with a repair dispatch. Follow controller next_step values until COMPLETED, EXHAUSTED, or a gate error. Never bypass a failed gate or edit worker artifacts yourself.
6. Return the final workflow status, business conclusion, report path, and relevant artifact hashes.

For every other argument, reject it and explain that this release accepts `self-check`, `replay`, or `live`.
