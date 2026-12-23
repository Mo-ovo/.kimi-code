import argparse
import json
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.package import describe_plugin
from runtime.recovery import quarantine_stale_artifact, reconcile


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reconcile and recover a RedTeam DD project")
    parser.add_argument("command", choices=("reconcile", "quarantine"))
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--reason", default="stale or duplicate worker report")
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "reconcile":
            result = reconcile(arguments.project, describe_plugin(PLUGIN_ROOT))
        else:
            if not arguments.artifact:
                raise ValueError("--artifact is required for quarantine")
            result = quarantine_stale_artifact(arguments.project, arguments.artifact, arguments.reason)
        exit_code = 0 if not result.get("blocked") else 1
    except Exception as error:
        result = {"status": "error", "error": str(error)}
        exit_code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
