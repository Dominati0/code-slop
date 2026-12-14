"""The web app's Fix and Explain panels: /api/v1/fix and /api/v1/lessons."""

from codeslop_api.main import create_app
from codeslop_api.settings import Settings
from fastapi.testclient import TestClient

SOURCE = "def read(path):\n    try:\n        return open(path).read()\n    except:\n        return None\n"


def client(**settings):
    return TestClient(create_app(Settings(rate_limit_per_minute=0, ai_rate_limit_per_minute=0, **settings)))


def test_fix_applies_and_verifies_without_writing():
    body = client().post("/api/v1/fix", json={"source": SOURCE}).json()
    assert body["changed"] is True
    assert "except Exception:" in body["fixed"]
    assert body["applied"][0]["rule_id"] == "CS013"
    assert body["applied"][0]["resolved"] is True
    assert body["comparison"]["validation"]["parses"] is True
    assert "CS013" in body["fixable_rules"]


def test_fix_without_fixes_is_unchanged():
    body = client().post("/api/v1/fix", json={"source": "x = 1\n"}).json()
    assert body["changed"] is False
    assert body["fixed"] == "x = 1\n"
    assert body["comparison"] is None


def test_fix_size_limit():
    assert client(max_source_bytes=10).post("/api/v1/fix", json={"source": SOURCE}).status_code == 413


def test_lessons_in_indonesian_skip_unknown_rules():
    body = client().post("/api/v1/lessons", json={"rule_ids": ["CS013", "CS999", "CS013"], "lang": "id"}).json()
    assert [lesson["rule_id"] for lesson in body] == ["CS013"]
    assert body[0]["language"] == "id"
    assert body[0]["exercise"] and body[0]["answer"]
