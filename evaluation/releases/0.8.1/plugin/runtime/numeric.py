from decimal import Decimal

COMPARISON_FIELDS = ("subject", "metric", "period", "scope", "unit")


def decimal_value(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"Assertion value is not numeric: {value!r}")
    return Decimal(str(value))


def compare_numeric(first, second, tolerance=Decimal("0")):
    mismatches = [field for field in COMPARISON_FIELDS if first.get(field) != second.get(field)]
    if mismatches:
        return {
            "verdict": "SCOPE_MISMATCH",
            "comparison_fields": list(COMPARISON_FIELDS),
            "mismatched_fields": mismatches,
        }
    left = decimal_value(first["value"])
    right = decimal_value(second["value"])
    delta = right - left
    verdict = "CONTRADICTION" if abs(delta) > tolerance else "PASS"
    return {
        "verdict": verdict,
        "comparison_fields": list(COMPARISON_FIELDS),
        "mismatched_fields": [],
        "left_value": str(left),
        "right_value": str(right),
        "delta": str(delta),
        "absolute_delta": str(abs(delta)),
        "tolerance": str(tolerance),
    }
