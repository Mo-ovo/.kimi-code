import json
import shutil
import sys
import tempfile
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.controller import RunController
from runtime.inputs import build_input_manifest, verify_input_manifest
from runtime.package import describe_plugin, sha256_file
from runtime.responder import AnswerBook
from runtime.store import read_jsonl
from runtime.tree import InterrogationTree

FIXTURE = PLUGIN_ROOT / "tests" / "fixtures" / "minimal-case"


def prepare_case(parent, name, run_id):
    root = Path(parent) / name
    shutil.copytree(FIXTURE, root)
    config = json.loads((root / "case.json").read_text(encoding="utf-8"))
    config["run_id"] = run_id
    config["candidate_id"] = f"CANDIDATE-{run_id}"
    manifest = build_input_manifest(root, config["case_id"])
    return root, config, manifest


def root_node():
    return {
        "node_id": "NODE-1",
        "parent_id": None,
        "canonical_question": "2025年合并毛利率是多少",
        "question": "2025年合并毛利率是多少？",
        "target": {"subject": "company", "metric": "gross_margin", "period": "2025", "scope": "consolidated", "unit": "ratio"},
        "dimension": "finance",
        "depth_level": "D1",
    }


def run_checks():
    package = describe_plugin(PLUGIN_ROOT)
    with tempfile.TemporaryDirectory() as temporary:
        root, config, manifest = prepare_case(temporary, "completed", "HARNESS-COMPLETED")
        controller = RunController(root)
        controller.create(config, manifest, package, sha256_file(root / "answer-book.json"))
        tree = InterrogationTree()
        tree.add_node(root_node())
        controller.update_tree(0, tree)
        dispatched = controller.dispatch(1, "ATTACK")
        book = AnswerBook.load(root)
        known = book.answer("Q-GM-INTERNAL", root, manifest)
        missing = book.answer("Q-NOT-PRESENT", root, manifest)
        completed = controller.complete(dispatched["state_revision"], "NEEDS_WORK")
        verify_input_manifest(root, manifest)
        events = read_jsonl(controller.trace_path)
        completion = {
            "status": completed["status"],
            "business_conclusion": completed["business_conclusion"],
            "attack_rounds": completed["budgets"]["used"]["attack_rounds"],
            "state_revision": completed["state_revision"],
            "trace_events": [event["event_type"] for event in events],
            "known_response_hash": known["response_hash"],
            "missing_response_status": missing["status"],
            "input_manifest_hash": manifest["manifest_hash"],
        }

        exhausted_root, exhausted_config, exhausted_manifest = prepare_case(temporary, "exhausted", "HARNESS-EXHAUSTED")
        exhausted_config["budgets"]["max_attack_rounds"] = 0
        exhausted_controller = RunController(exhausted_root)
        exhausted_controller.create(
            exhausted_config,
            exhausted_manifest,
            package,
            sha256_file(exhausted_root / "answer-book.json"),
        )
        exhausted = exhausted_controller.dispatch(0, "ATTACK")
        exhaustion = {
            "status": exhausted["status"],
            "business_conclusion": exhausted["business_conclusion"],
            "reasons": exhausted["exhaustion_reasons"],
        }

    if completion["status"] != "COMPLETED" or exhaustion["status"] != "EXHAUSTED":
        raise RuntimeError("Harness transition probes did not reach their expected states")
    return {
        "status": "ok",
        "check_type": "deterministic_harness_probe",
        "package_hash": package["package_hash"],
        "completion": completion,
        "exhaustion": exhaustion,
    }


def main():
    try:
        result = run_checks()
        exit_code = 0
    except Exception as error:
        result = {"status": "error", "error": str(error)}
        exit_code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
