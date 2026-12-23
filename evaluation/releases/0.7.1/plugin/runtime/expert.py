import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from runtime.package import sha256_file
from runtime.schemas import require_object, require_text
from runtime.store import atomic_write_json

SESSION_ID = re.compile(r"^[A-Za-z0-9_-]+$")


def session_root(project_root, session_id):
    if not SESSION_ID.fullmatch(session_id):
        raise ValueError("Expert session_id must contain only letters, digits, underscores, or hyphens")
    root = Path(project_root).resolve()
    path = (root / ".redteam" / "expert-intake" / session_id).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Expert session escapes project root")
    path.mkdir(parents=True, exist_ok=True)
    return path


def create_brief(project_root, session_id, questions):
    if not isinstance(questions, list) or not questions:
        raise ValueError("Expert brief requires at least one question")
    normalized = []
    for question in questions:
        require_object(question, ("question_id", "question", "expected_evidence_fields"), "expert question")
        require_text(question, "question_id")
        require_text(question, "question")
        if not question["expected_evidence_fields"]:
            raise ValueError("Expert questions must bind expected evidence fields")
        normalized.append(dict(question))
    brief = {
        "schema_version": "1.0",
        "session_id": session_id,
        "questions": normalized,
        "human_contact_required": True,
        "system_contacts_expert": False,
        "instructions": "A human founder or advisor conducts the interview. AI does not invent answers or expert identity.",
    }
    path = session_root(project_root, session_id) / "brief.json"
    atomic_write_json(path, brief)
    return {"status": "BRIEF_READY", "brief_path": str(path), "question_count": len(normalized)}


def intake_interview(project_root, session_id, memo_path, metadata):
    require_object(
        metadata,
        ("expert_id", "interview_date", "interviewer", "verification_method", "reviewer_approved"),
        "expert metadata",
    )
    for field in ("expert_id", "interviewer"):
        require_text(metadata, field)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", metadata["interview_date"]):
        raise ValueError("interview_date must use YYYY-MM-DD")
    root = Path(project_root).resolve()
    source = (root / memo_path).resolve()
    if not source.is_relative_to(root) or not source.is_file():
        raise ValueError("Expert memo must be an existing file inside the project root")
    source_hash = sha256_file(source)
    destination = session_root(project_root, session_id) / "memo.md"
    shutil.copyfile(source, destination)
    if sha256_file(destination) != source_hash:
        raise RuntimeError("Expert memo intake hash mismatch")
    verification_method = metadata["verification_method"]
    if verification_method not in {"NONE", "CALLBACK", "THIRD_PARTY_DOCUMENT"}:
        raise ValueError("Invalid expert verification_method")
    approved = metadata["reviewer_approved"] is True
    if approved and not metadata.get("approved_by"):
        raise ValueError("Human expert-evidence approval requires approved_by")
    verified = verification_method != "NONE" and bool(metadata.get("verification_ref")) and approved
    intake = {
        "schema_version": "1.0",
        "session_id": session_id,
        "source_path": str(source.relative_to(root)),
        "source_sha256": source_hash,
        "stored_memo_sha256": sha256_file(destination),
        "expert_id": metadata["expert_id"],
        "interview_date": metadata["interview_date"],
        "interviewer": metadata["interviewer"],
        "verification_method": verification_method,
        "verification_ref": metadata.get("verification_ref"),
        "reviewer_approved": approved,
        "approved_by": metadata.get("approved_by"),
        "evidence_level": "E3" if verified else "E1",
        "status": "VERIFIED" if verified else "PENDING_REVIEW",
        "system_contacted_expert": False,
        "recorded_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    intake_path = session_root(project_root, session_id) / "intake.json"
    atomic_write_json(intake_path, intake)
    return {"status": intake["status"], "evidence_level": intake["evidence_level"], "intake_path": str(intake_path)}
