import json

from codeslop_engine import ValidationStatus, compare

ORIGINAL = """\
def dedupe(items):
    seen = []
    for x in items:
        if x not in seen:
            seen.append(x)
    return seen
"""

FASTER = """\
def dedupe(items):
    seen = set()
    out = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out
"""


def test_improvement_is_measured_statically():
    result = compare(ORIGINAL, FASTER)
    assert result.validation.status == ValidationStatus.STATIC_CHECKS_PASSED
    assert result.validation.behavior_verified is False
    assert result.findings_resolved == {"CS008": 1}
    assert result.findings_introduced == {}
    assert result.score_delta > 0
    [fn] = result.functions
    assert (fn.time_before, fn.time_after) == ("O(n^2)", "O(n)")


def test_diff_marks_changed_lines():
    result = compare(ORIGINAL, FASTER)
    kinds = [d.kind for d in result.diff]
    assert kinds[0] == "equal"
    assert result.lines_removed == sum(k == "removed" for k in kinds)
    assert result.lines_added == sum(k == "added" for k in kinds)
    removed = [d for d in result.diff if d.kind == "removed"]
    assert any("seen = []" in d.text and d.original_line == 2 for d in removed)


def test_invalid_proposal_is_rejected():
    result = compare(ORIGINAL, "def dedupe(items:\n")
    assert result.validation.status == ValidationStatus.INVALID_SYNTAX
    assert result.validation.parses is False
    assert result.findings_resolved == {}
    assert result.score_delta is None


def test_interface_change_is_reported():
    result = compare(ORIGINAL, "def unique(items, key=None):\n    return list(dict.fromkeys(items))\n")
    assert result.validation.status == ValidationStatus.INTERFACE_CHANGED
    assert "removed `dedupe`" in result.validation.interface_changes
    assert "added `unique`" in result.validation.interface_changes


def test_signature_change_is_reported():
    result = compare(ORIGINAL, ORIGINAL.replace("def dedupe(items)", "def dedupe(items, key)"))
    assert result.validation.status == ValidationStatus.INTERFACE_CHANGED
    assert "signature changed" in result.validation.interface_changes[0]


def test_comparison_serialises():
    data = compare(ORIGINAL, FASTER).to_dict()
    json.dumps(data)
    assert data["validation"]["status"] == "static_checks_passed"
    assert data["original"]["schema_version"] == "1"
