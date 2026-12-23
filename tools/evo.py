import argparse
import json
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))
sys.path.insert(0, str(REPOSITORY_ROOT / "firm" / "redteam-dd"))

from runtime.inputs import verify_input_manifest
from runtime.package import describe_plugin, sha256_file
from runtime.store import append_jsonl, atomic_write_json, read_json
from tools.deploy_plugin import check_deployment, install_plugin


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def capture_projects(project_paths, feedback):
    capture_id = f"CAPTURE-{uuid.uuid4().hex}"
    root = REPOSITORY_ROOT / "evidence" / "evo" / "captures" / capture_id
    root.mkdir(parents=True, exist_ok=True)
    projects = []
    for project in project_paths:
        project = Path(project).resolve()
        if not project.is_relative_to(REPOSITORY_ROOT):
            raise ValueError(f"Capture project escapes repository root: {project}")
        state_path = project / ".redteam" / "state.json"
        trace_path = project / ".redteam" / "trace.jsonl"
        manifest_path = project / ".redteam" / "input-manifest.json"
        state = read_json(state_path)
        verify_input_manifest(project, read_json(manifest_path))
        target = root / project.name
        target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(state_path, target / "state.json")
        shutil.copyfile(trace_path, target / "trace.jsonl")
        projects.append(
            {
                "project": project.name,
                "run_id": state["run_id"],
                "status": state["status"],
                "state_revision": state["state_revision"],
                "package_version": state["package_version"],
                "state_sha256": sha256_file(target / "state.json"),
                "trace_sha256": sha256_file(target / "trace.jsonl"),
            }
        )
    manifest = {
        "schema_version": "1.0",
        "capture_id": capture_id,
        "feedback": feedback,
        "projects": projects,
        "created_at": utc_now(),
    }
    atomic_write_json(root / "manifest.json", manifest)
    return manifest


def adoption_errors(review, evaluation):
    errors = []
    if review.get("verdict") != "ACCEPT":
        errors.append("Independent review has not accepted the candidate")
    if review.get("candidate_hash") != sha256_file(REPOSITORY_ROOT / "evidence" / "evo" / "candidate-evaluation.json"):
        errors.append("Review is not bound to the current evaluation record")
    if review.get("candidate_id") != evaluation["candidate_package"]["version"]:
        errors.append("Review candidate version mismatch")
    if any(finding.get("severity") in {"BLOCKING", "MAJOR"} for finding in review.get("findings", [])):
        errors.append("Open BLOCKING or MAJOR review findings remain")
    if not evaluation.get("improvement_supported"):
        errors.append("Behavioral evidence does not support adoption")
    if evaluation.get("candidate_diff_file_count", 99) > 3:
        errors.append("Candidate exceeds the three-file editable surface")
    return errors


def adopt_candidate(review_path, actor, home=None):
    if not actor or not actor.strip():
        raise ValueError("Adoption requires the founder actor")
    review = read_json(review_path)
    evaluation = read_json(REPOSITORY_ROOT / "evidence" / "evo" / "candidate-evaluation.json")
    errors = adoption_errors(review, evaluation)
    if errors:
        raise RuntimeError("; ".join(errors))
    source = REPOSITORY_ROOT / "firm" / "redteam-dd"
    package = describe_plugin(source)
    if package["package_hash"] != evaluation["candidate_package"]["package_hash"]:
        raise RuntimeError("Current source differs from the evaluated candidate")
    home = Path(home).resolve() if home else Path.home() / ".kimi-code"
    installed = install_plugin(source, home)
    checked = check_deployment(source, home)
    if checked["status"] != "ok":
        raise RuntimeError("Candidate deployment verification failed")
    release = package["version"]
    archive = REPOSITORY_ROOT / "evaluation" / "releases" / release / "plugin"
    archive.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(home / "plugins" / "managed" / "redteam-dd", archive)
    home_archive = home / ".redteam" / "harness_versions" / release
    home_archive.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(archive, home_archive)
    adoption = {
        "schema_version": "1.0",
        "decision": "ADOPT",
        "release": release,
        "package_hash": package["package_hash"],
        "review_sha256": sha256_file(review_path),
        "founder_approval": {"actor": actor, "decision": "APPROVE", "recorded_at": utc_now()},
        "archive": str(archive),
        "home_archive": str(home_archive),
        "deployment": checked,
    }
    atomic_write_json(REPOSITORY_ROOT / "evidence" / "evo" / "adoption.json", adoption)
    append_jsonl(REPOSITORY_ROOT / "evidence" / "evo" / "history.jsonl", adoption)
    return adoption


def rollback_release(release, home):
    source = REPOSITORY_ROOT / "evaluation" / "releases" / release / "plugin"
    if not source.is_dir():
        raise ValueError(f"Unknown archived release: {release}")
    home = Path(home).resolve()
    installed = install_plugin(source, home)
    checked = check_deployment(source, home)
    if checked["status"] != "ok":
        raise RuntimeError("Rollback deployment verification failed")
    return {
        "decision": "ROLLBACK_VERIFIED",
        "release": release,
        "package_hash": installed["package_hash"],
        "home": str(home),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Capture, adopt, or roll back RedTeam DD releases")
    parser.add_argument("command", choices=("capture", "adopt", "rollback"))
    parser.add_argument("projects", nargs="*")
    parser.add_argument("--feedback", default="")
    parser.add_argument("--review", type=Path)
    parser.add_argument("--actor")
    parser.add_argument("--release")
    parser.add_argument("--home", type=Path)
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "capture":
            result = capture_projects(arguments.projects, arguments.feedback)
        elif arguments.command == "adopt":
            if not arguments.review or not arguments.actor:
                raise ValueError("adopt requires --review and --actor")
            result = adopt_candidate(arguments.review, arguments.actor, arguments.home)
        else:
            if not arguments.release or not arguments.home:
                raise ValueError("rollback requires --release and --home")
            result = rollback_release(arguments.release, arguments.home)
        exit_code = 0
    except Exception as error:
        result = {"status": "error", "error": str(error)}
        exit_code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
