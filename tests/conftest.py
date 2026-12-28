import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def downloads(tmp_path, monkeypatch):
    """Todo teste usa uma pasta temporaria, pra nunca mexer nas musicas e no historico de verdade."""
    from app.services import analysis_service, history_service, jobs

    root = tmp_path / "downloads"
    root.mkdir()
    monkeypatch.setattr(history_service, "DOWNLOAD_DIR", root)
    monkeypatch.setattr(history_service, "_HISTORY_FILE", root / "history.json")
    monkeypatch.setattr(jobs, "DOWNLOAD_DIR", root)
    monkeypatch.setattr(analysis_service, "_CACHE_FILE", root / "analysis.json")
    monkeypatch.setattr(analysis_service, "_cache", None)
    return root
