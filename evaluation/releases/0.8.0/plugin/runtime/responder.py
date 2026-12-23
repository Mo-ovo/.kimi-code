import hashlib
import json
from pathlib import Path

from runtime.inputs import InputError, validate_assertion_evidence, validate_evidence_refs
from runtime.schemas import require_object, require_text, validate_assertion


class AnswerBookError(ValueError):
    pass


def response_hash(value):
    content = {key: item for key, item in value.items() if key != "response_hash"}
    encoded = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class AnswerBook:
    def __init__(self, path, entries):
        self.path = Path(path).resolve()
        self.entries = dict(entries)

    @classmethod
    def load(cls, project_root, relative_path="answer-book.json"):
        root = Path(project_root).resolve()
        path = (root / relative_path).resolve()
        if not path.is_relative_to(root):
            raise AnswerBookError("Answer book must remain inside the project root")
        with path.open("r", encoding="utf-8") as handle:
            value = json.load(handle)
        require_object(value, ("schema_version", "answers"), "answer book")
        if not isinstance(value["answers"], list):
            raise AnswerBookError("answer book answers must be an array")
        entries = {}
        for entry in value["answers"]:
            require_object(entry, ("question_id", "answer", "evidence_refs", "assertions"), "answer entry")
            require_text(entry, "question_id")
            require_text(entry, "answer")
            if entry["question_id"] in entries:
                raise AnswerBookError(f"Duplicate answer question_id: {entry['question_id']}")
            if not isinstance(entry["assertions"], list):
                raise AnswerBookError("answer assertions must be an array")
            entries[entry["question_id"]] = dict(entry)
        return cls(path, entries)

    def answer(self, question_id, project_root, input_manifest):
        require_text({"question_id": question_id}, "question_id")
        entry = self.entries.get(question_id)
        if entry is None:
            response = {
                "question_id": question_id,
                "response_mode": "simulated",
                "responder_backend": "answer_book",
                "status": "UNSUPPORTED",
                "answer": "无法确认",
                "evidence_refs": [],
                "assertions": [],
            }
        else:
            validate_evidence_refs(entry["evidence_refs"], input_manifest)
            validated_assertions = []
            for assertion in entry["assertions"]:
                validated = validate_assertion(assertion)
                if validated["artifact_id"] not in entry["evidence_refs"]:
                    raise InputError(f"Assertion artifact is not listed in evidence_refs: {validated['artifact_id']}")
                validate_assertion_evidence(project_root, validated, input_manifest)
                validated_assertions.append(validated)
            response = {
                "question_id": question_id,
                "response_mode": "simulated",
                "responder_backend": "answer_book",
                "status": "ANSWERED",
                "answer": entry["answer"],
                "evidence_refs": list(entry["evidence_refs"]),
                "assertions": validated_assertions,
            }
        response["response_hash"] = response_hash(response)
        return response
