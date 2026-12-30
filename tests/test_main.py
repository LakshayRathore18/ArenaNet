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


def test_unknown_path_returns_404():
    with TestClient(create_app()) as client:
        assert client.get("/missing").status_code == 404
