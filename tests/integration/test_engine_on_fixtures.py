"""End-to-end: the sloppy fixture triggers exactly the rules it was written to trigger."""

from pathlib import Path

from codeslop_engine import analyze

EXPECTED = {"CS001", "CS002", "CS003", "CS004", "CS006", "CS007", "CS008", "CS009", "CS010",
            "CS011", "CS012", "CS013", "CS014", "CS017", "CS020"}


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
EXPECTED_JS = {"CS001", "CS002", "CS004", "CS007", "CS008", "CS009", "CS011", "CS012", "CS016", "CS017", "CS020"}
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


EXPECTED_C = {"CS001", "CS002", "CS004", "CS012", "CS020", "CS033"}
EXPECTED_CPP = {"CS001", "CS008", "CS009", "CS012", "CS017"}


def test_sloppy_c_and_cpp_fixtures_trigger_expected_rules():
    c = analyze((JS_FIXTURES / "c" / "sloppy.c").read_text(), filename="sloppy.c")
    cpp = analyze((JS_FIXTURES / "cpp" / "sloppy.cpp").read_text(), filename="sloppy.cpp")
    assert (c.language, cpp.language) == ("c", "cpp")
    assert {f.rule_id for f in c.findings} == EXPECTED_C
    assert {f.rule_id for f in cpp.findings} == EXPECTED_CPP
    times = {f.name: f.time_complexity.notation for f in [*c.metrics.functions, *cpp.metrics.functions]}
    assert times["to_upper"] == "O(n^2)" and times["common"] == "O(n^2)" and times["has_duplicates"] == "O(n^2)"


def test_clean_c_and_cpp_fixtures_have_no_findings_and_full_score():
    for path in (JS_FIXTURES / "c" / "clean.c", JS_FIXTURES / "cpp" / "clean.cpp"):
        report = analyze(path.read_text(), filename=str(path))
        assert report.findings == [], path
        assert report.score.overall == 100


def test_examples_match_the_fixtures():
    root = JS_FIXTURES.parent.parent / "examples"
    assert (root / "sloppy.c").read_text() == (JS_FIXTURES / "c" / "sloppy.c").read_text()
    assert (root / "sloppy.cpp").read_text() == (JS_FIXTURES / "cpp" / "sloppy.cpp").read_text()


# A deliberately sloppy C program (an AI's answer to "write the most slop code"). Before rules CS018–CS028 and
# the issue-density bound it scored 97.4 with three findings.
ENTERPRISE_FINDINGS = {
    ("CS025", 2), ("CS025", 5),                      # <stdlib.h> only for NULL; <math.h> unused
    ("CS026", 14), ("CS026", 15), ("CS026", 17),     # SYSTEM_VERSION, ENTERPRISE_MODE, NumberData
    ("CS021", 43),                                   # a banner above nearly every function
    ("CS019", 49),                                   # number == number
    ("CS022", 54),                                   # is_valid = 0 in every else
    ("CS023", 85), ("CS023", 86), ("CS023", 98),     # copies of a and b; final_result relayed
    ("CS018", 93), ("CS018", 123),                   # for (i < 1), while (counter < 1)
    ("CS020", 108), ("CS020", 373),                  # nested ifs without else
    ("CS012", 138),                                  # if (...) return 1; else return 0;
    ("CS028", 182), ("CS028", 198), ("CS028", 200),  # strcpy from a parameter, sprintf, strcpy
    ("CS026", 194),                                  # format_result is never called
    ("CS027", 198),                                  # sprintf into a temporary, then strcpy
    ("CS015", 222), ("CS015", 345),                  # 70- and 78-line functions
    ("CS001", 347), ("CS001", 364),                  # configuration, temporary_number
    ("CS024", 369),                                  # the loop that only writes temporary_number
}


def test_enterprise_c_slop_is_found_and_scores_low():
    path = JS_FIXTURES / "c" / "enterprise.c"
    report = analyze(path.read_text(), filename=str(path))
    assert {(f.rule_id, f.location.line) for f in report.findings} == ENTERPRISE_FINDINGS
    score = report.score
    # Spread over seven dimensions, the findings still average 87; the issue density is what pulls it down.
    assert score.dimension_average > 80
    assert score.overall == 100 - score.issue_density
    assert score.overall < 50
