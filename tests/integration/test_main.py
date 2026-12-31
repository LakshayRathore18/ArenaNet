from fastapi.testclient import TestClient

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


def test_browser_page_and_assets_are_served_locally():
    with TestClient(create_app()) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert page.headers["content-type"].startswith("text/html")
        assert "Create room" in page.text
        assert "/static/app.js" in page.text
        assert client.get("/static/app.js").status_code == 200
        assert client.get("/static/style.css").status_code == 200
        assert client.get("/static/missing.js").status_code == 404


def test_unknown_path_returns_404():
    with TestClient(create_app()) as client:
        assert client.get("/missing").status_code == 404
