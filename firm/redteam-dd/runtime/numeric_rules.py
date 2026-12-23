import csv
import re
from decimal import Decimal
from pathlib import Path

TEXT_PATTERNS = (
    re.compile(r"(?P<period>20\d{2})\s*年[^\n。]{0,40}?合并(?:口径)?毛利率[^0-9\n]{0,16}(?P<value>0\.\d+|1\.0+)"),
)


def evidence_ids(case_root):
    index = case_root / "inputs" / "evidence-index.draft.json"
    if not index.exists():
        return {}
    import json
    value = json.loads(index.read_text(encoding="utf-8"))
    return {artifact["path"]: artifact["artifact_id"] for artifact in value.get("artifacts", [])}


def extract_gross_margin_claims(case_root):
    case_root = Path(case_root).resolve()
    root = case_root / "inputs" if (case_root / "inputs").exists() else case_root
    ids = evidence_ids(case_root)
    claims = []
    for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
        if not path.is_file() or path.suffix.lower() not in {".csv", ".md", ".txt"}:
            continue
        relative = path.relative_to(root).as_posix()
        source_domain = relative.split("/")[0]
        artifact_id = ids.get(relative, f"{source_domain}:{Path(relative).relative_to(source_domain).as_posix()}")
        content = path.read_text(encoding="utf-8-sig")
        if path.suffix.lower() == ".csv":
            for row in csv.reader(content.splitlines()):
                if len(row) < 4 or row[2] != "gross_margin":
                    continue
                if not re.fullmatch(r"0\.\d+|1\.0+", row[3]):
                    continue
                quote = ",".join(row)
                claims.append(make_claim(row[0], row[1], row[3], artifact_id, relative, source_domain, quote))
        for pattern in TEXT_PATTERNS:
            for match in pattern.finditer(content):
                claims.append(make_claim(match["period"], "consolidated", match["value"], artifact_id, relative, source_domain, match.group(0)))
    unique = {}
    for claim in claims:
        key = (claim["artifact_id"], claim["period"], claim["scope"], claim["value"], claim["verbatim_quote"])
        unique[key] = claim
    return list(unique.values())


def make_claim(period, scope, value, artifact_id, path, source_domain, quote):
    return {
        "subject": "company",
        "metric": "gross_margin",
        "period": period,
        "scope": scope,
        "unit": "ratio",
        "value": str(Decimal(value)),
        "artifact_id": artifact_id,
        "path": path,
        "source_domain": source_domain,
        "verbatim_quote": quote,
    }


def detect_numeric_conflicts(case_root):
    claims = extract_gross_margin_claims(case_root)
    findings = []
    internal = [claim for claim in claims if claim["source_domain"] in {"internal", "internal_private"}]
    external = [claim for claim in claims if claim["source_domain"] == "external"]
    for left in internal:
        for right in external:
            if left["period"] != right["period"] or left["scope"] != right["scope"]:
                continue
            delta = Decimal(right["value"]) - Decimal(left["value"])
            if delta == 0:
                continue
            findings.append(
                {
                    "finding_id": f"RULE-{left['artifact_id']}-{right['artifact_id']}",
                    "type": "NUMERIC_CONFLICT",
                    "business_status": "CONTRADICTION",
                    "severity_candidate": "MAJOR",
                    "evidence_refs": sorted({left["artifact_id"], right["artifact_id"]}),
                    "fact": {field: left[field] for field in ("subject", "metric", "period", "scope", "unit")},
                    "assertions": [left, right],
                    "delta": str(delta),
                }
            )
    return findings
