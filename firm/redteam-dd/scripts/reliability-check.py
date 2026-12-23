import json
import re
import subprocess
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]


def main():
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            str(PLUGIN_ROOT / "tests"),
            "-p",
            "test_reliability.py",
            "-v",
        ],
        cwd=PLUGIN_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = process.stdout + process.stderr
    match = re.search(r"Ran (\d+) tests", output)
    result = {
        "status": "ok" if process.returncode == 0 and match else "error",
        "check_type": "reliability_regression",
        "tests_run": int(match.group(1)) if match else 0,
        "exit_code": process.returncode,
        "coverage": [
            "interactive pause and evidence-bound human response",
            "expert brief and E1/E3 intake",
            "trace repair with preserved original",
            "input and package-version mismatch blocking",
            "stale report quarantine without retry consumption",
            "terminal state no-auto-resume",
            "worker Running bucket",
        ],
    }
    if process.returncode != 0:
        result["output"] = output
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return process.returncode


if __name__ == "__main__":
    sys.exit(main())
