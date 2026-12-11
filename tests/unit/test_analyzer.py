import json

import pytest
from codeslop_engine import EngineConfig, SourceTooLargeError, UnsupportedLanguageError, all_rules, analyze


def test_syntax_error_returns_report_not_exception():
    report = analyze("def f(:\n", filename="bad.py")
    assert report.parsed is False
    assert report.syntax_error.line == 1
    assert report.score is None and report.findings == []


def test_unsupported_language_raises():
    with pytest.raises(UnsupportedLanguageError):
        analyze("class Main {}", filename="Main.java")


def test_source_size_limit():
    with pytest.raises(SourceTooLargeError):
        analyze("x = 1\n" * 100, config=EngineConfig(max_source_bytes=50))


def test_report_is_json_serialisable_with_stable_top_level_keys(fixture_source):
    data = analyze(fixture_source("sloppy.py"), filename="sloppy.py").to_dict()
    json.dumps(data)
    assert set(data) == {
        "schema_version", "engine_version", "language", "filename", "parsed",
        "syntax_error", "findings", "metrics", "score", "strengths", "ai_style",
    }
    assert data["findings"][0]["severity"] in {"info", "low", "medium", "high"}


def test_findings_are_sorted_by_location(fixture_source):
    report = analyze(fixture_source("sloppy.py"))
    lines = [f.location.line for f in report.findings]
    assert lines == sorted(lines)


def test_rule_catalogue_ids_are_unique():
    ids = [r.rule_id for r in all_rules()]
    assert len(ids) == len(set(ids)) >= 17


def test_config_thresholds_are_respected():
    source = "def f(a, b, c):\n    return a\n"
    assert not analyze(source).findings
    report = analyze(source, config=EngineConfig(max_parameters=2))
    assert [f.rule_id for f in report.findings] == ["CS016"]
