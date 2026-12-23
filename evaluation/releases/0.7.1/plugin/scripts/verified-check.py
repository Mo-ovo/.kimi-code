import json
import shutil
import sys
import tempfile
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.package import describe_plugin
from runtime.store import read_json
from runtime.workflow import VerticalSliceWorkflow

FIXTURE = PLUGIN_ROOT / "tests" / "fixtures" / "verified-case"


def replay_once(parent, name):
    root = Path(parent) / name
    shutil.copytree(FIXTURE, root)
    workflow = VerticalSliceWorkflow(root)
    result = workflow.replay(describe_plugin(PLUGIN_ROOT))
    manifest = read_json(result["manifest_path"])
    return {
        "status": result["status"],
        "business_conclusion": result["business_conclusion"],
        "report_hash": result["report_hash"],
        "candidate_hash": result["state"]["verified_artifacts"]["candidate"],
        "delivery_review_hash": result["state"]["verified_artifacts"]["delivery_review"],
        "defense_playbook_hash": result["state"]["verified_artifacts"]["defense_playbook"],
        "coverage_hash": result["state"]["verified_artifacts"]["coverage"],
        "manifest_artifacts": manifest["artifacts"],
        "approval_type": manifest["founder_approval"]["approval_type"],
    }


def main():
    try:
        with tempfile.TemporaryDirectory() as temporary:
            first = replay_once(temporary, "first")
            second = replay_once(temporary, "second")
        if first != second or first["status"] != "COMPLETED":
            raise RuntimeError("Verified delivery replay did not reproduce reviewed outputs")
        result = {
            "status": "ok",
            "check_type": "verified_delivery_replay",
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
