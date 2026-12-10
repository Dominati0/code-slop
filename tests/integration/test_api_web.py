import pytest
from codeslop_api.main import create_app
from codeslop_api.settings import Settings
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Code Slop</title>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("outside dist")
    return TestClient(create_app(Settings(rate_limit_per_minute=0, web_dist=str(dist))))


def test_serves_assets_and_spa_routes(client):
    assert client.get("/assets/app.js").text == "console.log(1)"
    for path in ("/", "/analyze", "/lab", "/docs"):
        response = client.get(path)
        assert response.status_code == 200 and "<title>Code Slop</title>" in response.text


def test_api_still_wins(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.get("/api/v1/nope").status_code == 404


def test_no_path_traversal(client):
    assert "outside dist" not in client.get("/../secret.txt").text
    assert "outside dist" not in client.get("/%2e%2e/secret.txt").text


def test_missing_build_fails_fast(tmp_path):
    with pytest.raises(RuntimeError, match=r"index\.html"):
        create_app(Settings(web_dist=str(tmp_path)))
