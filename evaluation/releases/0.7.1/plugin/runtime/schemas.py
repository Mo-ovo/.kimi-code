import hashlib
import json
import re
import unicodedata
from datetime import date

SOURCE_DOMAINS = {"internal", "external", "interview_memos", "internal_private"}
DIMENSIONS = {"technology", "commercialization", "finance", "team", "legal", "intellectual_property"}
DEPTHS = {"D1", "D2", "D3"}
COVERAGE_STATUSES = {"UNEXPLORED", "PARTIAL", "COVERED", "BLOCKED"}
BUSINESS_STATUSES = {"PASS", "WEAK", "CONTRADICTION", "UNSUPPORTED", "CONFLICTED"}
EVIDENCE_LEVELS = {"E0", "E1", "E2", "E3"}
REVIEW_STATUSES = {"PENDING", "ACCEPTED", "REVISE", "CONFLICTED"}
SEVERITIES = {"CRITICAL", "MAJOR", "MINOR"}
HEX_256 = re.compile(r"^[0-9a-f]{64}$")


class SchemaError(ValueError):
    pass


def require_object(value, fields, label):
    if not isinstance(value, dict):
        raise SchemaError(f"{label} must be an object")
    missing = [field for field in fields if field not in value]
    if missing:
        raise SchemaError(f"{label} is missing fields: {', '.join(missing)}")
    return value


def require_text(value, field):
    if not isinstance(value.get(field), str) or not value[field].strip():
        raise SchemaError(f"{field} must be a non-empty string")


def validate_assertion(value):
    fields = (
        "assertion_id", "subject", "metric", "value", "period", "scope", "source_domain",
        "artifact_id", "speaker", "role", "date", "verbatim_quote", "source_type", "source_hash", "round",
    )
    require_object(value, fields, "assertion")
    for field in ("assertion_id", "subject", "metric", "period", "scope", "artifact_id", "speaker", "role", "verbatim_quote", "source_type", "source_hash"):
        require_text(value, field)
    if value["source_domain"] not in SOURCE_DOMAINS:
        raise SchemaError(f"Invalid source_domain: {value['source_domain']}")
    if not isinstance(value["round"], int) or value["round"] < 0:
        raise SchemaError("assertion round must be a non-negative integer")
    try:
        date.fromisoformat(value["date"])
    except (TypeError, ValueError) as error:
        raise SchemaError("assertion date must use YYYY-MM-DD") from error
    if not HEX_256.fullmatch(value["source_hash"]):
        raise SchemaError("source_hash must be a lowercase SHA-256 digest")
    return dict(value)


def validate_finding(value):
    fields = (
        "finding_id", "node_id", "trial_id", "type", "business_status", "severity_candidate",
        "evidence_refs", "contributor_roles", "review_status",
    )
    require_object(value, fields, "finding")
    for field in ("finding_id", "node_id", "trial_id", "type"):
        require_text(value, field)
    if value["business_status"] not in BUSINESS_STATUSES:
        raise SchemaError(f"Invalid finding business_status: {value['business_status']}")
    if value["severity_candidate"] not in SEVERITIES:
        raise SchemaError(f"Invalid severity_candidate: {value['severity_candidate']}")
    if value["review_status"] not in REVIEW_STATUSES:
        raise SchemaError(f"Invalid review_status: {value['review_status']}")
    if not isinstance(value["evidence_refs"], list) or not all(isinstance(item, str) for item in value["evidence_refs"]):
        raise SchemaError("finding evidence_refs must be a string array")
    if not isinstance(value["contributor_roles"], list) or not value["contributor_roles"]:
        raise SchemaError("finding contributor_roles must be a non-empty array")
    return dict(value)


def validate_coverage_cell(value):
    fields = (
        "dimension", "depth", "coverage_status", "business_status", "evidence_level",
        "required_check_ids", "completed_check_ids", "review_status",
    )
    require_object(value, fields, "coverage cell")
    if value["dimension"] not in DIMENSIONS:
        raise SchemaError(f"Invalid dimension: {value['dimension']}")
    if value["depth"] not in DEPTHS:
        raise SchemaError(f"Invalid depth: {value['depth']}")
    if value["coverage_status"] not in COVERAGE_STATUSES:
        raise SchemaError(f"Invalid coverage_status: {value['coverage_status']}")
    if value["business_status"] not in BUSINESS_STATUSES:
        raise SchemaError(f"Invalid business_status: {value['business_status']}")
    if value["evidence_level"] not in EVIDENCE_LEVELS:
        raise SchemaError(f"Invalid evidence_level: {value['evidence_level']}")
    if value["review_status"] not in REVIEW_STATUSES:
        raise SchemaError(f"Invalid review_status: {value['review_status']}")
    required = value["required_check_ids"]
    completed = value["completed_check_ids"]
    if not isinstance(required, list) or not isinstance(completed, list):
        raise SchemaError("coverage check IDs must be arrays")
    if not set(completed).issubset(set(required)):
        raise SchemaError("completed_check_ids must be a subset of required_check_ids")
    if value["coverage_status"] == "COVERED" and set(required) != set(completed):
        raise SchemaError("COVERED cells must complete every required check")
    return dict(value)


def fact_signature(value):
    fields = {field: value.get(field) for field in ("subject", "metric", "period", "scope", "unit")}
    encoded = json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def normalize_question(value):
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return "".join(character for character in normalized if not character.isspace() and not unicodedata.category(character).startswith("P"))


def question_fingerprint(canonical_question, target=None):
    require_text({"canonical_question": canonical_question}, "canonical_question")
    target_signature = fact_signature(target or {})
    digest = hashlib.sha256()
    digest.update(normalize_question(canonical_question).encode("utf-8"))
    digest.update(b"\0")
    digest.update(target_signature.encode("ascii"))
    return digest.hexdigest()
