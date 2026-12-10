"""The AI-style heuristic: signals fire on the corpus's slop, stay quiet on its rewrites, and never touch the
score."""

import json
import textwrap
from pathlib import Path

import pytest
from codeslop_engine import analyze
from codeslop_engine.style import DISCLAIMER, restates

CORPUS = Path(__file__).parent.parent / "fixtures" / "slop-corpus"
ENTRIES = json.loads((CORPUS / "corpus.json").read_text())["entries"]
HEURISTIC = [e for e in ENTRIES if e["detection"] == "heuristic"]


def signals(source: str, filename: str) -> set[str]:
    report = analyze(textwrap.dedent(source), filename=filename)
    return {s.signal_id for s in report.ai_style.signals}


@pytest.mark.parametrize("entry", HEURISTIC, ids=[e["id"] for e in HEURISTIC])
def test_heuristic_corpus_entries_raise_a_signal(entry):
    path = CORPUS / entry["path"] / entry["slop"]
    style = analyze(path.read_text(), filename=path.name).ai_style
    assert style.assessment != "insufficient_evidence" and style.signals


@pytest.mark.parametrize("entry", ENTRIES, ids=[e["id"] for e in ENTRIES])
def test_clean_rewrites_raise_no_signal(entry):
    path = CORPUS / entry["path"] / entry["clean"]
    assert analyze(path.read_text(), filename=path.name).ai_style.signals == []


def test_signals_never_change_the_score():
    from codeslop_engine.scoring import score

    path = CORPUS / "python" / "restating-comments" / "slop.py"
    report = analyze(path.read_text(), filename=path.name)
    assert report.ai_style.signals
    again = score(report.findings, report.metrics, path.read_text())
    assert again.overall == report.score.overall


def test_every_assessment_carries_the_disclaimer():
    report = analyze("x = 1\n", filename="a.py")
    assert report.ai_style.assessment == "insufficient_evidence"
    assert report.ai_style.disclaimer == DISCLAIMER
    assert "not a determination of authorship" in DISCLAIMER


@pytest.mark.parametrize(("comment", "code"), [
    ("Increment the count", "count += 1"),
    ("Add the number to the total", "total += number"),
    ("Loop through each user", "for user in users:"),
    ("Return the average", "return average"),
    ("Check if the user is active", "if user.active:"),
])
def test_restating_comments(comment, code):
    assert restates(comment, code)


@pytest.mark.parametrize(("comment", "code"), [
    ("Retry once: the first request after a reconnect often times out", "retry(req)"),
    ("Check if the count is zero to avoid division by zero", "if count == 0:"),  # says why
    ("TODO: return the cached copy", "return value"),
    ("Binary search: the list is sorted by start time", "lo, hi = 0, len(xs)"),
])
def test_explanatory_comments_are_not_restating(comment, code):
    assert not restates(comment, code)


def test_section_headings_are_not_restating_comments():
    source = "".join(f"### Table {i}\n\ntable_{i} = {{}}\n\n" for i in range(5))
    assert "AIS001" not in signals(source, "a.py")


def test_redundant_type_check_needs_a_matching_annotation():
    flagged = ("def f(x: int) -> int:\n    if not isinstance(x, int):\n        raise TypeError('x')\n"
               "    return x\n" + "\n".join(f"y{i} = {i}" for i in range(8)) + "\n")
    assert "AIS011" in signals(flagged, "a.py")
    assert "AIS011" not in signals(flagged.replace("x: int", "x"), "a.py")


def test_emoji_and_mock_data():
    source = "def f():\n    print('✅ Done!')\n    return {'name': 'John Doe'}\n" + "x = 1\n" * 8
    assert {"AIS004", "AIS006"} <= signals(source, "a.py")


def test_short_files_are_insufficient_evidence():
    report = analyze("def f():\n    # Return the value\n    return value\n", filename="a.py")
    assert report.ai_style.assessment == "insufficient_evidence"


def test_the_ai_prompt_receives_the_signals():
    from codeslop_ai.prompts import AI_STYLE_RULES, engine_context

    path = CORPUS / "python" / "restating-comments" / "slop.py"
    context = engine_context(analyze(path.read_text(), filename=path.name))
    assert {s["id"] for s in context["style_signals"]} >= {"AIS001", "AIS002"}
    assert "style_signals" in AI_STYLE_RULES and "must not claim" in AI_STYLE_RULES
