"""The API analyses JavaScript and TypeScript through the same engine call as Python."""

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


def test_analyze_js_by_filename_is_exactly_the_engine_report(client):
    source = (FIXTURES / "javascript" / "sloppy.js").read_text()
    response = client.post("/api/v1/analyze", json={"source": source, "filename": "sloppy.js"})
    assert response.status_code == 200
    assert response.json() == analyze(source, filename="sloppy.js").to_dict()
    assert response.json()["language"] == "javascript"


def test_analyze_snippet_with_explicit_language(client):
    body = client.post("/api/v1/analyze", json={"source": "const x: number = 1;\n", "language": "typescript"}).json()
    assert body["language"] == "typescript" and body["parsed"] is True


def test_typescript_sent_as_python_is_a_syntax_error_not_a_guess(client):
    body = client.post("/api/v1/analyze", json={"source": "const x: number = 1;\n", "language": "python"}).json()
    assert body["parsed"] is False


def test_js_syntax_error_is_a_normal_response(client):
    body = client.post("/api/v1/analyze", json={"source": "function f( {\n", "language": "javascript"}).json()
    assert body["parsed"] is False and body["syntax_error"]["line"] == 1


def test_methodology_lists_languages_per_rule(client):
    rules = {r["rule_id"]: r for r in client.get("/api/v1/methodology").json()["rules"]}
    assert rules["CS004"]["languages"] == ["python", "javascript", "typescript", "c", "cpp", "java", "go"]
    assert rules["CS014"]["languages"] == ["python"]  # defaults are evaluated per call in JS
