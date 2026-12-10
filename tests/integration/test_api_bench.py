from codeslop_api.main import create_app
from codeslop_api.settings import Settings
from fastapi.testclient import TestClient

SLOW = (
    "def dedupe(items):\n    seen = []\n    for x in items:\n        if x not in seen:\n"
    "            seen.append(x)\n    return seen\n"
)
FAST = "def dedupe(items):\n    return list(dict.fromkeys(items))\n"
BODY = {"original": SLOW, "proposed": FAST, "function": "dedupe", "sizes": [10, 100, 1000]}


def make(**kw):
    base = {"rate_limit_per_minute": 0, "bench_rate_limit_per_minute": 0, "benchmarks_enabled": True}
    return TestClient(create_app(Settings(**{**base, **kw})))


def test_disabled_by_default():
    client = TestClient(create_app(Settings(rate_limit_per_minute=0)))
    assert client.get("/api/v1/health").json()["benchmarks"]["enabled"] is False
    assert client.post("/api/v1/benchmark", json=BODY).status_code == 503


def test_health_lists_input_kinds():
    bench = make().get("/api/v1/health").json()["benchmarks"]
    assert bench["enabled"] is True and "list[int]" in bench["input_kinds"] and bench["max_n"] == 100_000


def test_compare_two_versions():
    body = make().post("/api/v1/benchmark", json=BODY).json()
    assert body["all_outputs_match"] is True
    assert [row["n"] for row in body["sizes"]] == [10, 100, 1000]
    assert body["original"]["growth"]["exponent"] is not None
    assert body["limits"]["memory_bytes"] > 0


def test_single_version():
    body = make().post("/api/v1/benchmark", json={**BODY, "proposed": None}).json()
    assert body["original"]["ok"] is True and "proposed" not in body


def test_validation_errors_are_400():
    client = make()
    assert client.post("/api/v1/benchmark", json={**BODY, "function": "nope"}).status_code == 400
    assert client.post("/api/v1/benchmark", json={**BODY, "sizes": [10**6]}).status_code == 400
    assert client.post("/api/v1/benchmark", json={**BODY, "input_kind": "graph"}).status_code == 400


def test_sandbox_failures_are_reported():
    body = {**BODY, "proposed": None, "original": "import socket\ndef dedupe(x): return 1"}
    result = make().post("/api/v1/benchmark", json=body).json()
    assert result["original"]["ok"] is False and result["original"]["error"]["error"] == "Blocked"


def test_rate_limited():
    client = make(bench_rate_limit_per_minute=1)
    body = {**BODY, "sizes": [10]}
    assert client.post("/api/v1/benchmark", json=body).status_code == 200
    assert client.post("/api/v1/benchmark", json=body).status_code == 429
