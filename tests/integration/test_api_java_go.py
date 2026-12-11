"""The API analyses Java and Go through the same engine call as Python."""

from pathlib import Path

import pytest
from codeslop_api.main import create_app
from codeslop_api.settings import Settings
from codeslop_engine import analyze
from fastapi.testclient import TestClient

FIXTURES = Path(__file__).parent.parent / "fixtures"


@pytest.fixture
def client():
    return TestClient(create_app(Settings(rate_limit_per_minute=0)))


@pytest.mark.parametrize(("path", "language"), [("java/Sloppy.java", "java"), ("go/sloppy.go", "go")])
def test_analyze_by_filename_is_exactly_the_engine_report(client, path, language):
    source = (FIXTURES / path).read_text()
    filename = Path(path).name
    response = client.post("/api/v1/analyze", json={"source": source, "filename": filename})
    assert response.status_code == 200
    assert response.json() == analyze(source, filename=filename).to_dict()
    assert response.json()["language"] == language


@pytest.mark.parametrize(("source", "language"), [("class A {}\n", "java"), ("package p\n", "go")])
def test_explicit_language(client, source, language):
    body = client.post("/api/v1/analyze", json={"source": source, "language": language}).json()
    assert body["language"] == language and body["parsed"] is True


def test_methodology_lists_java_and_go_rules(client):
    rules = {r["rule_id"]: r for r in client.get("/api/v1/methodology").json()["rules"]}
    assert rules["CS060"]["languages"] == ["java"]
    assert rules["CS062"]["languages"] == ["go"]


@pytest.mark.parametrize("name", ["Clean.java", "clean.go"])
def test_clean_fixtures_have_no_findings(name):
    folder = "java" if name.endswith(".java") else "go"
    report = analyze((FIXTURES / folder / name).read_text(), filename=name)
    assert report.findings == [] and report.score.overall == 100
