import argparse
import json
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.expert import create_brief, intake_interview
from runtime.store import read_json


def main(argv=None):
    parser = argparse.ArgumentParser(description="RedTeam DD human expert interview intake")
    parser.add_argument("command", choices=("brief", "intake"))
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--session", required=True)
    parser.add_argument("--questions", type=Path)
    parser.add_argument("--memo", type=Path)
    parser.add_argument("--metadata", type=Path)
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "brief":
            if not arguments.questions:
                raise ValueError("--questions is required for brief")
            result = create_brief(arguments.project, arguments.session, read_json(arguments.questions))
        else:
            if not arguments.memo or not arguments.metadata:
                raise ValueError("--memo and --metadata are required for intake")
            result = intake_interview(arguments.project, arguments.session, arguments.memo, read_json(arguments.metadata))
        exit_code = 0
    except Exception as error:
        result = {"status": "error", "error": str(error)}
        exit_code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
