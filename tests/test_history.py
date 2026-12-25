import time

import pytest

from app.services import history_service


@pytest.fixture
def downloads(tmp_path, monkeypatch):
    root = tmp_path / "downloads"
    root.mkdir()
    monkeypatch.setattr(history_service, "DOWNLOAD_DIR", root)
    monkeypatch.setattr(history_service, "_HISTORY_FILE", root / "history.json")
    return root


def _add(entry_id, path, age_days=0):
    history_service.add_entry(entry_id, "t", "a", "youtube", "320", 10, 124.0, str(path))
    if age_days:
        entries = history_service._load()
        entries[-1]["downloaded_at"] = time.time() - age_days * 86400
        history_service._save(entries)


def _song(root, name):
    folder = root / name
    folder.mkdir()
    song = folder / "song.mp3"
    song.write_bytes(b"x")
    return song


def test_delete_removes_folder(downloads):
    song = _song(downloads, "job1")
    _add("job1", song)
    assert history_service.delete_entry("job1")
    assert not song.parent.exists()
    assert history_service.get_stats()["total_songs"] == 0


def test_delete_never_touches_outside_downloads(downloads, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    song = outside / "song.mp3"
    song.write_bytes(b"x")
    _add("job1", song)
    assert history_service.delete_entry("job1")
    assert song.exists()


def test_delete_never_removes_downloads_root(downloads):
    song = downloads / "song.mp3"
    song.write_bytes(b"x")
    _add("job1", song)
    history_service.delete_entry("job1")
    assert downloads.exists()


def test_delete_unknown_id(downloads):
    assert history_service.delete_entry("nope") is False


def test_prune_drops_missing_files(downloads):
    _add("gone", downloads / "gone" / "song.mp3")
    _add("kept", _song(downloads, "kept"))
    assert history_service.prune() == 1
    assert [e["id"] for e in history_service._load()] == ["kept"]


def test_prune_deletes_old_only_when_enabled(downloads):
    old = _song(downloads, "old")
    _add("old", old, age_days=40)
    _add("new", _song(downloads, "new"))

    assert history_service.prune(0) == 0
    assert old.exists()

    assert history_service.prune(30) == 1
    assert not old.parent.exists()
    assert [e["id"] for e in history_service._load()] == ["new"]
