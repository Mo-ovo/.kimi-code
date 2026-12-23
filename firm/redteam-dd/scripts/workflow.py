import argparse
import json
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.package import describe_plugin
from runtime.workflow import VerticalSliceWorkflow


def main(argv=None):
    parser = argparse.ArgumentParser(description="Controller for the RedTeam DD vertical slice")
    parser.add_argument("command", choices=("start", "submit-attack", "submit-specialist", "submit-review", "submit-coach", "submit-delivery-review", "submit-human", "approve", "replay", "status"))
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--role", choices=("EVIDENCE_AUDITOR", "ASSUMPTION_BREAKER"))
    parser.add_argument("--actor")
    parser.add_argument("--decision", choices=("APPROVE", "REJECT"))
    parser.add_argument("--note", default="")
    arguments = parser.parse_args(argv)
    try:
        workflow = VerticalSliceWorkflow(arguments.project)
        if arguments.command == "start":
            result = workflow.start(describe_plugin(PLUGIN_ROOT))
        elif arguments.command == "replay":
            result = workflow.replay(describe_plugin(PLUGIN_ROOT))
        elif arguments.command == "status":
            result = workflow.terminal_result(workflow.controller.load_state())
        elif arguments.command == "approve":
            if not arguments.actor or not arguments.decision:
                raise ValueError("--actor and --decision are required for founder approval")
            result = workflow.approve(arguments.actor, arguments.decision, arguments.note)
        else:
            if not arguments.artifact:
                raise ValueError("--artifact is required for submissions")
            if arguments.command == "submit-attack":
                result = workflow.submit_attack(arguments.artifact)
            elif arguments.command == "submit-specialist":
                if not arguments.role:
                    raise ValueError("--role is required for specialist submissions")
                result = workflow.submit_specialist(arguments.role, arguments.artifact)
            elif arguments.command == "submit-human":
                result = workflow.submit_human_response(arguments.artifact)
            elif arguments.command == "submit-coach":
                result = workflow.submit_coach(arguments.artifact)
            elif arguments.command == "submit-delivery-review":
                result = workflow.submit_delivery_review(arguments.artifact)
            else:
                result = workflow.submit_review(arguments.artifact)
        exit_code = 0
    except Exception as error:
        result = {"status": "error", "error": str(error)}
        exit_code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
