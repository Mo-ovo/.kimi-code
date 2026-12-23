---
name: expert-mode
description: Prepare or intake a human expert interview with explicit provenance and evidence-level controls.
---

Resolve the plugin root as the parent of the parent of this `SKILL.md` directory. Treat the current working directory as the client project.

For a brief request, create or use a JSON question list containing question_id, question, and expected_evidence_fields. Run `scripts/expert.py brief --project <current-project> --session <session-id> --questions <question-file>`.

For an intake request, obtain the human-provided memo and metadata JSON with expert_id, interview_date, interviewer, verification_method, verification_ref, reviewer_approved, and approved_by. Run `scripts/expert.py intake --project <current-project> --session <session-id> --memo <memo-file> --metadata <metadata-file>`.

The system never contacts an expert automatically and never invents an answer, identity, credential, or verification record. Ordinary interview material starts at E1. E3 requires CALLBACK or THIRD_PARTY_DOCUMENT, a verification_ref, and explicit human approval. Return the generated brief or intake path, status, and evidence level.
