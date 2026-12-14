import pytest
from codeslop_api.main import create_app
from codeslop_api.ratelimit import RateLimiter
from codeslop_api.settings import Settings
from codeslop_engine import all_rules, analyze
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    return TestClient(create_app(Settings(rate_limit_per_minute=0)))


def test_health_reports_engine_version(client):
    import codeslop_engine

    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok"
    assert body["engine_version"] == codeslop_engine.__version__
    assert body["supported_languages"] == ["python", "javascript", "typescript", "c", "cpp", "java", "go"]


def test_analyze_returns_exactly_the_engine_report(client, fixture_source):
    source = fixture_source("sloppy.py")
    response = client.post("/api/v1/analyze", json={"source": source, "filename": "sloppy.py"})
    assert response.status_code == 200
    assert response.json() == analyze(source, filename="sloppy.py").to_dict()


def test_analyze_snippet_without_filename_defaults_to_python(client):
    body = client.post("/api/v1/analyze", json={"source": "x = 1\n"}).json()
    assert body["language"] == "python" and body["parsed"] is True


def test_syntax_error_is_a_normal_response(client):
    body = client.post("/api/v1/analyze", json={"source": "def f(:\n"}).json()
    assert body["parsed"] is False and body["syntax_error"]["line"] == 1


def test_unsupported_language_is_400(client):
    response = client.post("/api/v1/analyze", json={"source": "fn main() {}", "filename": "main.rs"})
    assert response.status_code == 400
    assert "not supported" in response.json()["detail"]


def test_language_field_is_validated(client):
    assert client.post("/api/v1/analyze", json={"source": "x", "language": "cobol"}).status_code == 422


def test_missing_source_is_422(client):
    assert client.post("/api/v1/analyze", json={}).status_code == 422


def test_oversized_source_is_413():
    client = TestClient(create_app(Settings(max_source_bytes=100, rate_limit_per_minute=0)))
    response = client.post("/api/v1/analyze", json={"source": "x = 1\n" * 30})
    assert response.status_code == 413


def test_oversized_body_rejected_before_parsing():
    client = TestClient(create_app(Settings(max_source_bytes=10, rate_limit_per_minute=0)))
    response = client.post("/api/v1/analyze", content=b"{" + b" " * 10_000 + b"}",
                           headers={"content-type": "application/json"})
    assert response.status_code == 413


def test_rate_limit_returns_429_with_retry_after():
    client = TestClient(create_app(Settings(rate_limit_per_minute=2)))
    for _ in range(2):
        assert client.post("/api/v1/analyze", json={"source": "x = 1\n"}).status_code == 200
    response = client.post("/api/v1/analyze", json={"source": "x = 1\n"})
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1
    assert client.get("/api/v1/health").status_code == 200  # reads are not limited


def test_rate_limiter_window_slides():
    now = [0.0]
    limiter = RateLimiter(2, window_seconds=60, clock=lambda: now[0])
    assert limiter.check("a") is None and limiter.check("a") is None
    assert limiter.check("a") == pytest.approx(60)
    assert limiter.check("b") is None
    now[0] = 61
    assert limiter.check("a") is None


def test_methodology_comes_from_the_engine(client):
    body = client.get("/api/v1/methodology").json()
    assert abs(sum(body["weights"].values()) - 1) < 1e-9
    assert [r["rule_id"] for r in body["rules"]] == [r.rule_id for r in all_rules()]
    assert all(r["rationale"] for r in body["rules"])


def test_cors_allows_configured_origin_only():
    client = TestClient(create_app(Settings(cors_origins=("https://app.example",), rate_limit_per_minute=0)))
    ok = client.options("/api/v1/analyze", headers={"Origin": "https://app.example",
                                                    "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "https://app.example"
    bad = client.options("/api/v1/analyze", headers={"Origin": "https://evil.example",
                                                     "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in bad.headers


def test_openapi_documents_report_schema(client):
    schema = client.get("/api/openapi.json").json()
    assert "AnalysisReport" in schema["components"]["schemas"]


def test_settings_from_env():
    settings = Settings.from_env({
        "CODESLOP_CORS_ORIGINS": "https://a.dev, https://b.dev",
        "CODESLOP_ENV": "prod",
        "CODESLOP_RATE_LIMIT_PER_MINUTE": "5",
        "CODESLOP_TRUST_PROXY_HEADERS": "true",
    })
    assert settings.cors_origins == ("https://a.dev", "https://b.dev")
    assert settings.environment == "prod" and settings.rate_limit_per_minute == 5 and settings.trust_proxy_headers
