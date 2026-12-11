"""The API analyses C and C++ through the same engine call as Python."""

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


@pytest.mark.parametrize(("path", "language"), [("c/sloppy.c", "c"), ("cpp/sloppy.cpp", "cpp")])
def test_analyze_by_filename_is_exactly_the_engine_report(client, path, language):
    source = (FIXTURES / path).read_text()
    filename = Path(path).name
    response = client.post("/api/v1/analyze", json={"source": source, "filename": filename})
    assert response.status_code == 200
    assert response.json() == analyze(source, filename=filename).to_dict()
    assert response.json()["language"] == language


def test_explicit_language(client):
    body = client.post("/api/v1/analyze", json={"source": "int main(void) { return 0; }\n", "language": "c"}).json()
    assert body["language"] == "c" and body["parsed"] is True


def test_methodology_lists_c_languages_per_rule(client):
    rules = {r["rule_id"]: r for r in client.get("/api/v1/methodology").json()["rules"]}
    assert rules["CS009"]["languages"] == ["python", "javascript", "typescript", "cpp", "java", "go"]
    assert rules["CS014"]["languages"] == ["python"]


def test_compare_refuses_c(client):
    response = client.post("/api/v1/compare", json={"original": "int x;", "proposed": "int y;", "filename": "a.c"})
    assert response.status_code == 400
