import json
import shutil
import sys
import tempfile
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.package import describe_plugin
from runtime.store import read_json, read_jsonl
from runtime.trials import TrialStore
from runtime.workflow import VerticalSliceWorkflow

FIXTURE = PLUGIN_ROOT / "tests" / "fixtures" / "team-case"


def replay_once(parent, name):
    root = Path(parent) / name
    shutil.copytree(FIXTURE, root)
    workflow = VerticalSliceWorkflow(root)
    result = workflow.replay(describe_plugin(PLUGIN_ROOT))
    state = read_json(workflow.controller.state_path)
    coverage = read_json(workflow.round_root(1) / "coverage.json")
    return {
        "status": result["status"],
        "business_conclusion": result["business_conclusion"],
        "report_hash": result["report_hash"],
        "candidate_hash": state["verified_artifacts"]["candidate"],
        "coverage_hash": state["verified_artifacts"]["coverage"],
        "review_hash": state["verified_artifacts"]["review"],
        "coverage_cells": coverage["cells"],
        "trials": TrialStore(workflow.controller.trials_path).summary(),
        "trace_events": [event["event_type"] for event in read_jsonl(workflow.controller.trace_path)],
    }


def main():
    try:
        with tempfile.TemporaryDirectory() as temporary:
            first = replay_once(temporary, "first")
            second = replay_once(temporary, "second")
        if first != second or first["status"] != "COMPLETED":
            raise RuntimeError("Parallel team replay did not reproduce exactly")
        result = {
            "status": "ok",
            "check_type": "parallel_team_replay",
            "package_hash": describe_plugin(PLUGIN_ROOT)["package_hash"],
            "exact_repeat": True,
            "result": first,
        }
        exit_code = 0
    except Exception as error:
        result = {"status": "error", "error": str(error)}
        exit_code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
