"""End-to-end: the sloppy fixture triggers exactly the rules it was written to trigger."""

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
