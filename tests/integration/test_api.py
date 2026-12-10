from codeslop_api.main import create_app
from codeslop_api.settings import Settings
from fastapi.testclient import TestClient


def test_health_reports_engine_version():
    import codeslop_engine

    client = TestClient(create_app(Settings()))
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["engine_version"] == codeslop_engine.__version__
    assert body["supported_languages"] == ["python"]


def test_settings_from_env():
    settings = Settings.from_env({"CODESLOP_CORS_ORIGINS": "https://a.dev, https://b.dev", "CODESLOP_ENV": "prod"})
    assert settings.cors_origins == ("https://a.dev", "https://b.dev")
    assert settings.environment == "prod"
