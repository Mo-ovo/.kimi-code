import json
import shutil
import sys
import tempfile
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.package import describe_plugin, sha256_file
from runtime.store import read_json, read_jsonl
from runtime.trials import TrialStore
from runtime.workflow import VerticalSliceWorkflow

FIXTURE = PLUGIN_ROOT / "tests" / "fixtures" / "minimal-case"


def replay_once(parent, name):
    root = Path(parent) / name
    shutil.copytree(FIXTURE, root)
    workflow = VerticalSliceWorkflow(root)
    result = workflow.replay(describe_plugin(PLUGIN_ROOT))
    report = Path(result["report_path"]).read_bytes()
    state = read_json(workflow.controller.state_path)
    events = read_jsonl(workflow.controller.trace_path)
    trials = TrialStore(workflow.controller.trials_path).summary()
    return {
        "status": result["status"],
        "business_conclusion": result["business_conclusion"],
        "report_hash": sha256_file(Path(result["report_path"])),
        "report": report.decode("utf-8"),
        "candidate_hash": state["verified_artifacts"]["candidate"],
        "review_hash": state["verified_artifacts"]["review"],
        "trace_events": [event["event_type"] for event in events],
        "trials": trials,
    }


def main():
    try:
        with tempfile.TemporaryDirectory() as temporary:
            first = replay_once(temporary, "first")
            second = replay_once(temporary, "second")
        identical = first == second
        if first["status"] != "COMPLETED" or first["business_conclusion"] != "NEEDS_WORK" or not identical:
            raise RuntimeError("Vertical slice replay did not reproduce exactly")
        first.pop("report")
        result = {
            "status": "ok",
            "check_type": "vertical_slice_replay",
            "package_hash": describe_plugin(PLUGIN_ROOT)["package_hash"],
            "exact_repeat": identical,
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
