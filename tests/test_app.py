import pytest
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


@pytest.mark.parametrize(
    "body",
    [
        {"source": "spotify", "ref": "--config"},
        {"source": "spotify", "ref": "https://open.spotify.com/playlist/abc"},
        {"source": "youtube", "ref": "http://localhost:8000/"},
        {"source": "youtube", "ref": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "quality": "999"},
    ],
)
def test_download_rejects_invalid_request(body):
    with TestClient(app) as client:
        assert client.post("/api/download", json=body).status_code == 400


def test_youtube_download_retries_on_403(monkeypatch):
    import yt_dlp

    from app.services import youtube_service

    calls = []

    class FakeYdl:
        def __init__(self, opts): ...
        def __enter__(self): return self
        def __exit__(self, *exc): ...
        def download(self, urls):
            calls.append(urls)
            if len(calls) == 1:
                raise yt_dlp.utils.DownloadError("HTTP Error 403: Forbidden")

    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYdl)
    monkeypatch.setattr(youtube_service.time, "sleep", lambda s: None)
    youtube_service._download("x", {})
    assert len(calls) == 2
