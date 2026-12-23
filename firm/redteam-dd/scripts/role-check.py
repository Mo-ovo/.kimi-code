import argparse
import json
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from runtime.assumptions import validate_assumption_report
from runtime.evidence import validate_evidence_report
from runtime.package import sha256_file
from runtime.store import read_json


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate a standalone RedTeam DD role artifact")
    parser.add_argument("role", choices=("EVIDENCE_AUDITOR", "ASSUMPTION_BREAKER"))
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    arguments = parser.parse_args(argv)
    try:
        request = read_json(arguments.request)
        artifact = read_json(arguments.artifact)
        state = {
            "active_request_id": request["request_id"],
            "run_id": request["run_id"],
            "candidate_id": request["candidate_id"],
        }
        if arguments.role == "EVIDENCE_AUDITOR":
            validated = validate_evidence_report(artifact, request, state)
            counts = {"assessments": len(validated["assessments"]), "findings": len(validated["findings"])}
        else:
            validated = validate_assumption_report(artifact, request, state)
            counts = {"assumptions": len(validated["assumptions"]), "questions": len(validated["questions"])}
        result = {
            "status": "ok",
            "role": arguments.role,
            "request_id": request["request_id"],
            "artifact_hash": sha256_file(arguments.artifact),
            **counts,
        }
        exit_code = 0
    except Exception as error:
        result = {"status": "error", "role": arguments.role, "error": str(error)}
        exit_code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
