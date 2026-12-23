---
name: start
description: Start or resume an evidence-bound RedTeam DD case, or verify the installed plugin.
---

If the arguments are exactly `self-check`:

1. Resolve the plugin root as the parent of the parent of this `SKILL.md` directory.
2. Run `<plugin-root>/scripts/check.py`, `<plugin-root>/scripts/harness-check.py`, `<plugin-root>/scripts/workflow-check.py`, `<plugin-root>/scripts/team-check.py`, `<plugin-root>/scripts/verified-check.py`, and `<plugin-root>/scripts/reliability-check.py` with Python, in that order.
3. Return all six JSON outputs verbatim in that order. These checks use temporary directories and must not create or modify project state.

If the arguments are exactly `replay`:

1. Treat the current working directory as the client project.
2. Run `<plugin-root>/scripts/workflow.py replay --project <current-project>` with Python.
3. Return the controller result and generated report path. Do not dispatch model agents during replay.

If the arguments are `live` or empty:

1. Treat the current working directory as the client project. Run `<plugin-root>/scripts/workflow.py start --project <current-project>` and read the controller result.
2. For `AWAIT_SPECIALISTS`, take every request in requests and dispatch all of them in parallel using each request's agent_type. Each subagent receives its request_path and exact output_path. After they return, submit each result with `workflow.py submit-attack` for CONTRADICTION_HUNTER or `workflow.py submit-specialist --role <role>` for the other roles. Do not dispatch Reviewer until the controller returns AWAIT_REVIEW.
3. For `AWAIT_ATTACK`, dispatch a fresh `redteam-dd-contradiction-hunter` subagent. Give it the attack request_path, bind it to the active request, and require it to write the exact output_path. After it returns, run `workflow.py submit-attack --project <current-project> --artifact <attack-output-path>`.
4. For `AWAIT_REVIEW`, dispatch a fresh `redteam-dd-reviewer` subagent with the review request_path. Require the exact output_path, then run `workflow.py submit-review --project <current-project> --artifact <review-output-path>`.
5. For `AWAIT_COACH`, dispatch a fresh `redteam-dd-defense-coach` subagent with the coach request_path. Require the playbook_path and coach-return output_path, then run `workflow.py submit-coach --project <current-project> --artifact <coach-return-path>`.
6. For `AWAIT_DELIVERY_REVIEW`, dispatch a fresh `redteam-dd-reviewer` subagent with the delivery-review request_path, then run `workflow.py submit-delivery-review --project <current-project> --artifact <delivery-review-path>`.
7. For `AWAITING_HUMAN_INPUT`, stop and present the response-request path. The founder writes the requested human-response JSON and then invokes `/redteam-dd:start respond`. Do not answer for the founder.
8. For `AWAIT_FOUNDER_APPROVAL`, stop and present the redteam report, defense playbook, review verdict, and business conclusion. Do not approve on the founder's behalf. Tell the user to review the files and then invoke `/redteam-dd:start approve` to approve.
9. If the controller returns another attack, specialist, or coach dispatch after a REVISE decision, continue with a repair dispatch. Follow controller next_step values until COMPLETED, EXHAUSTED, AWAITING_HUMAN_INPUT, AWAIT_FOUNDER_APPROVAL, or a gate error. Never bypass a failed gate or edit worker artifacts yourself.
10. Return the final workflow status, business conclusion, report path, and relevant artifact hashes.

If the arguments are exactly `respond`:

1. Read the current response-request through `workflow.py start --project <current-project>` and confirm AWAITING_HUMAN_INPUT.
2. Run `workflow.py submit-human --project <current-project> --artifact <response-output-path>` using the exact path in that request.
3. Return the resulting controller next_step. Do not create or edit the founder's response.

If the arguments are exactly `approve`:

1. Confirm that the controller is at AWAIT_FOUNDER_APPROVAL. The user's explicit command is the approval action.
2. Determine the current founder identity from `git config user.name` or the current OS user.
3. Run `workflow.py approve --project <current-project> --actor <founder-identity> --decision APPROVE --note "Approved through the Kimi TUI"`.
4. Return the delivery manifest path and final status. Do not use this command to bypass an earlier gate.

For every other argument, reject it and explain that this release accepts `self-check`, `replay`, `live`, `respond`, or `approve`.
