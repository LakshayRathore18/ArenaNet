from fastapi.testclient import TestClient

from app import main
from app.main import create_app


def test_health_follows_lifespan():
    app = create_app()
    client = TestClient(app)
    assert client.get("/healthz").status_code == 503

    with client:
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    assert app.state.ready is False


def test_browser_page_and_assets_are_served_locally(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "WEB_BUILD_DIR", tmp_path)
    assets = tmp_path / "assets"
    assets.mkdir()
    (tmp_path / "index.html").write_text(
        '<script type="module" src="/assets/index-test.js"></script>', encoding="utf-8"
    )
    (assets / "index-test.js").write_text("export {};", encoding="utf-8")
    (assets / "index-test.css").write_text("body {}", encoding="utf-8")
    with TestClient(create_app()) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert page.headers["content-type"].startswith("text/html")
        assert page.headers["cache-control"] == "no-cache"
        assert "/assets/index-test.js" in page.text
        assert client.get("/assets/index-test.js").text == "export {};"
        assert client.get("/assets/index-test.css").text == "body {}"
        assert client.get("/assets/missing.js").status_code == 404


def test_missing_browser_build_leaves_health_available(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "WEB_BUILD_DIR", tmp_path / "dist")
    with TestClient(create_app()) as client:
        assert client.get("/healthz").status_code == 200
        response = client.get("/")
        assert response.status_code == 503
        assert "npm --prefix frontend run build" in response.json()["detail"]


def test_unknown_path_returns_404():
    with TestClient(create_app()) as client:
        assert client.get("/missing").status_code == 404
