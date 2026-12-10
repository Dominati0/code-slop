"""End-to-end: the sloppy fixture triggers exactly the rules it was written to trigger."""

from pathlib import Path

from codeslop_engine import analyze

EXPECTED = {"CS001", "CS002", "CS003", "CS004", "CS006", "CS007", "CS008", "CS009", "CS010",
            "CS011", "CS012", "CS013", "CS014", "CS017"}


def test_sloppy_fixture_triggers_expected_rules(fixture_source):
    report = analyze(fixture_source("sloppy.py"), filename="sloppy.py")
    assert {f.rule_id for f in report.findings} == EXPECTED


def test_engine_can_analyse_its_own_source():
    from pathlib import Path

    import codeslop_engine

    for path in Path(codeslop_engine.__file__).parent.rglob("*.py"):
        report = analyze(path.read_text(), filename=str(path))
        assert report.parsed, path
        assert 0 <= report.score.overall <= 100


JS_FIXTURES = Path(__file__).parent.parent / "fixtures"
EXPECTED_JS = {"CS001", "CS002", "CS004", "CS007", "CS008", "CS009", "CS011", "CS012", "CS016", "CS017"}
EXPECTED_TS = {"CS001", "CS007", "CS008", "CS012", "CS017"}


def test_sloppy_js_fixture_triggers_expected_rules():
    path = JS_FIXTURES / "javascript" / "sloppy.js"
    report = analyze(path.read_text(), filename=str(path))
    assert report.language == "javascript"
    assert {f.rule_id for f in report.findings} == EXPECTED_JS


def test_sloppy_ts_fixture_triggers_expected_rules():
    path = JS_FIXTURES / "typescript" / "sloppy.ts"
    report = analyze(path.read_text(), filename=str(path))
    assert report.language == "typescript"
    assert {f.rule_id for f in report.findings} == EXPECTED_TS


def test_clean_js_fixture_has_no_findings_and_full_score():
    path = JS_FIXTURES / "javascript" / "clean.js"
    report = analyze(path.read_text(), filename=str(path))
    assert report.findings == []
    assert report.score.overall == 100


def test_sloppy_js_scores_below_clean_js():
    sloppy = analyze((JS_FIXTURES / "javascript" / "sloppy.js").read_text(), filename="sloppy.js")
    clean = analyze((JS_FIXTURES / "javascript" / "clean.js").read_text(), filename="clean.js")
    assert sloppy.score.overall < clean.score.overall
