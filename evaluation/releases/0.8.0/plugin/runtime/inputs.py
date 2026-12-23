import hashlib
import json
from pathlib import Path

from runtime.package import sha256_file
from runtime.schemas import SOURCE_DOMAINS, validate_assertion

INPUT_DOMAINS = ("internal", "external", "interview_memos", "internal_private")
SENSITIVE_SUFFIXES = {".pem", ".key"}
TEXT_SUFFIXES = {".csv", ".json", ".md", ".txt"}


class InputError(ValueError):
    pass


class InputChangedError(InputError):
    def __init__(self, differences):
        self.differences = list(differences)
        super().__init__("; ".join(self.differences))


def canonical_manifest(value):
    return {
        "schema_version": value["schema_version"],
        "case_id": value["case_id"],
        "artifacts": value["artifacts"],
    }


def compute_manifest_hash(value):
    encoded = json.dumps(canonical_manifest(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def safe_input_path(root, relative):
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise InputError(f"Input path escapes project root: {relative}")
    return path


def build_input_manifest(project_root, case_id, required_domains=("internal", "external", "interview_memos")):
    root = Path(project_root).resolve()
    if not root.is_dir():
        raise InputError(f"Project root is not a directory: {root}")
    if not isinstance(case_id, str) or not case_id.strip():
        raise InputError("case_id must be a non-empty string")
    unknown = set(required_domains) - SOURCE_DOMAINS
    if unknown:
        raise InputError(f"Unknown required source domains: {sorted(unknown)}")
    artifacts = []
    found_domains = set()
    for domain in INPUT_DOMAINS:
        directory = root / domain
        if not directory.exists():
            continue
        if directory.is_symlink() or not directory.is_dir():
            raise InputError(f"Input domain must be a real directory: {domain}")
        for path in sorted(directory.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
            relative = path.relative_to(root).as_posix()
            if any(part.startswith(".") for part in Path(relative).parts):
                raise InputError(f"Hidden input files are not accepted: {relative}")
            if path.is_symlink():
                raise InputError(f"Input links are not accepted: {relative}")
            if path.is_dir():
                continue
            if path.suffix.lower() in SENSITIVE_SUFFIXES:
                raise InputError(f"Sensitive input files are not accepted: {relative}")
            resolved = path.resolve()
            if not resolved.is_relative_to(directory.resolve()):
                raise InputError(f"Input path escapes its source domain: {relative}")
            artifacts.append(
                {
                    "artifact_id": f"{domain}:{path.relative_to(directory).as_posix()}",
                    "path": relative,
                    "source_domain": domain,
                    "sha256": sha256_file(path),
                    "size_bytes": path.stat().st_size,
                }
            )
            found_domains.add(domain)
    missing = [domain for domain in required_domains if domain not in found_domains]
    if missing:
        raise InputError(f"Required input domains are empty or missing: {', '.join(missing)}")
    manifest = {"schema_version": "1.0", "case_id": case_id, "artifacts": artifacts}
    manifest["manifest_hash"] = compute_manifest_hash(manifest)
    return manifest


def verify_input_manifest(project_root, expected):
    current = build_input_manifest(project_root, expected["case_id"], required_domains=())
    differences = []
    expected_artifacts = {item["artifact_id"]: item for item in expected["artifacts"]}
    current_artifacts = {item["artifact_id"]: item for item in current["artifacts"]}
    for artifact_id in sorted(expected_artifacts.keys() - current_artifacts.keys()):
        differences.append(f"MISSING:{artifact_id}")
    for artifact_id in sorted(current_artifacts.keys() - expected_artifacts.keys()):
        differences.append(f"ADDED:{artifact_id}")
    for artifact_id in sorted(expected_artifacts.keys() & current_artifacts.keys()):
        if expected_artifacts[artifact_id] != current_artifacts[artifact_id]:
            differences.append(f"CHANGED:{artifact_id}")
    if expected.get("manifest_hash") != compute_manifest_hash(expected):
        differences.append("INVALID_STORED_MANIFEST_HASH")
    if differences:
        raise InputChangedError(differences)
    return current


def artifact_map(manifest):
    return {artifact["artifact_id"]: artifact for artifact in manifest["artifacts"]}


def validate_evidence_refs(references, manifest):
    if not isinstance(references, list) or not all(isinstance(item, str) for item in references):
        raise InputError("evidence_refs must be a string array")
    artifacts = artifact_map(manifest)
    missing = [reference for reference in references if reference not in artifacts]
    if missing:
        raise InputError(f"Unknown evidence references: {', '.join(missing)}")
    return [artifacts[reference] for reference in references]


def validate_assertion_evidence(project_root, assertion, manifest):
    assertion = validate_assertion(assertion)
    artifacts = validate_evidence_refs([assertion["artifact_id"]], manifest)
    artifact = artifacts[0]
    if artifact["source_domain"] != assertion["source_domain"]:
        raise InputError(f"Assertion source domain does not match artifact: {assertion['assertion_id']}")
    if artifact["sha256"] != assertion["source_hash"]:
        raise InputError(f"Assertion source hash does not match artifact: {assertion['assertion_id']}")
    path = safe_input_path(project_root, artifact["path"])
    if sha256_file(path) != artifact["sha256"]:
        raise InputError(f"Input changed while validating assertion: {assertion['artifact_id']}")
    if path.suffix.lower() not in TEXT_SUFFIXES:
        raise InputError(f"Verbatim quote validation requires a text artifact: {artifact['path']}")
    content = path.read_text(encoding="utf-8-sig")
    if assertion["verbatim_quote"] not in content:
        raise InputError(f"Assertion verbatim quote was not found: {assertion['assertion_id']}")
    return artifact
