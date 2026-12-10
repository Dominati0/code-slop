"""API tests for /compare, /explain and /optimize. AI calls use a fake provider; nothing leaves the machine."""

import pytest
from codeslop_ai import AIConfig, ProviderError, RefusalError
from codeslop_api.main import create_app
from codeslop_api.settings import Settings
from fastapi.testclient import TestClient

SOURCE = (
    "def dedupe(items):\n    seen = []\n    for x in items:\n        if x not in seen:\n"
    "            seen.append(x)\n    return seen\n"
)
FASTER = (
    "def dedupe(items):\n    seen = set()\n    out = []\n    for x in items:\n        if x not in seen:\n"
    "            seen.add(x)\n            out.append(x)\n    return out\n"
)
EXPLAIN = {
    "summary": "List membership inside a loop.",
    "findings": [{"finding_id": 0, "explanation": "Use a set.", "improved_snippet": None}],
    "overengineering": [],
    "tradeoffs": [],
    "ai_style": {"assessment": "insufficient_evidence", "signals": [], "reasoning": "Short."},
}
OPTIMIZE = {"proposed_code": FASTER, "summary": "Use a set.", "changes": [], "expected_effects": "Linear time."}


class FakeProvider:
    name = "anthropic"
    model = "claude-opus-5-5"

    def __init__(self, answer=None, error=None):
        self.answer, self.error, self.calls = answer, error, 0

    def generate_json(self, **_):
        self.calls += 1
        if self.error:
            raise self.error
        return self.answer


def make(provider=None, **settings):
    base = {"rate_limit_per_minute": 0, "ai_rate_limit_per_minute": 0}
    if provider:
        base["ai"] = AIConfig(provider="anthropic")
    return TestClient(create_app(Settings(**{**base, **settings}), provider=provider))


def test_health_reports_ai_off_by_default():
    assert make().get("/api/v1/health").json()["ai"] == {
        "enabled": False, "provider": None, "model": None, "destination": None,
    }


def test_health_reports_ai_destination():
    ai = make(FakeProvider()).get("/api/v1/health").json()["ai"]
    assert ai["enabled"] is True
    assert ai["model"] == "claude-opus-5-5"
    assert ai["destination"] == "Anthropic API (api.anthropic.com)"


def test_compare_works_without_ai():
    body = make().post("/api/v1/compare", json={"original": SOURCE, "proposed": FASTER}).json()
    assert body["validation"]["status"] == "static_checks_passed"
    assert body["validation"]["behavior_verified"] is False
    assert body["findings_resolved"] == {"CS008": 1}


def test_compare_size_limit():
    client = make(max_source_bytes=50)
    assert client.post("/api/v1/compare", json={"original": "x = 1\n", "proposed": "y = 2\n" * 20}).status_code == 413


@pytest.mark.parametrize("path", ["/api/v1/explain", "/api/v1/optimize"])
def test_ai_endpoints_503_when_not_configured(path):
    response = make().post(path, json={"source": SOURCE, "third_party_consent": True})
    assert response.status_code == 503


@pytest.mark.parametrize("path", ["/api/v1/explain", "/api/v1/optimize"])
def test_ai_endpoints_require_consent(path):
    provider = FakeProvider(EXPLAIN)
    response = make(provider).post(path, json={"source": SOURCE})
    assert response.status_code == 400
    assert "api.anthropic.com" in response.json()["detail"]
    assert provider.calls == 0


def test_ai_rejects_syntax_errors_without_calling_provider():
    provider = FakeProvider(EXPLAIN)
    response = make(provider).post("/api/v1/explain", json={"source": "def f(:\n", "third_party_consent": True})
    assert response.status_code == 422
    assert provider.calls == 0


def test_explain():
    body = make(FakeProvider(EXPLAIN)).post(
        "/api/v1/explain", json={"source": SOURCE, "third_party_consent": True}).json()
    assert body["generated_by_ai"] is True
    assert body["findings"][0]["rule_id"] == "CS008"
    assert "not a determination of authorship" in body["ai_style"]["disclaimer"]


def test_optimize():
    body = make(FakeProvider(OPTIMIZE)).post(
        "/api/v1/optimize", json={"source": SOURCE, "filename": "d.py", "third_party_consent": True}).json()
    assert body["comparison"]["validation"]["status"] == "static_checks_passed"


@pytest.mark.parametrize(("error", "status"), [(RefusalError("declined"), 422), (ProviderError("down"), 502)])
def test_provider_failures(error, status):
    response = make(FakeProvider(error=error)).post(
        "/api/v1/explain", json={"source": SOURCE, "third_party_consent": True})
    assert response.status_code == status


def test_ai_rate_limit_is_separate():
    client = make(FakeProvider(EXPLAIN), ai_rate_limit_per_minute=1)
    payload = {"source": SOURCE, "third_party_consent": True}
    assert client.post("/api/v1/explain", json=payload).status_code == 200
    assert client.post("/api/v1/explain", json=payload).status_code == 429
    assert client.post("/api/v1/analyze", json={"source": SOURCE}).status_code == 200


def test_openapi_lists_new_endpoints():
    paths = make().get("/api/openapi.json").json()["paths"]
    assert {"/api/v1/compare", "/api/v1/explain", "/api/v1/optimize"} <= set(paths)


def test_ai_and_compare_are_python_only_for_now():
    provider = FakeProvider(EXPLAIN)
    client = make(provider)
    js = {"source": "export const f = (x) => x;\n", "filename": "f.js", "third_party_consent": True}
    response = client.post("/api/v1/explain", json=js)
    assert response.status_code == 400 and "Python only" in response.json()["detail"]
    assert provider.calls == 0
    response = client.post("/api/v1/compare", json={"original": "a;", "proposed": "b;", "filename": "f.ts"})
    assert response.status_code == 400 and "Python only" in response.json()["detail"]
