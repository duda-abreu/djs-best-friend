from fastapi.testclient import TestClient

from app.main import app


def test_home_page_renders():
    with TestClient(app) as client:
        resp = client.get("/")
    assert resp.status_code == 200
    assert "dj's best friend" in resp.text


def test_auth_status():
    with TestClient(app) as client:
        resp = client.get("/auth/status")
    assert resp.status_code == 200
    assert "authenticated" in resp.json()


def test_unknown_job_is_404():
    with TestClient(app) as client:
        resp = client.get("/api/download/naoexiste/status")
    assert resp.status_code == 404
