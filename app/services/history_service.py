import json
import shutil
import threading
import time
from pathlib import Path
from typing import Optional

from app.config import DOWNLOAD_DIR

_HISTORY_FILE = DOWNLOAD_DIR / "history.json"
_lock = threading.Lock()


def _load() -> list[dict]:
    if not _HISTORY_FILE.exists():
        return []
    with open(_HISTORY_FILE, encoding="utf-8") as f:
        return json.load(f)


def _save(entries: list[dict]) -> None:
    with open(_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def add_entry(
    entry_id: str,
    title: str,
    artist: str,
    source: str,
    quality: str,
    size_bytes: int,
    bpm: Optional[float],
    file_path: Optional[str] = None,
) -> None:
    with _lock:
        entries = _load()
        entries.append(
            {
                "id": entry_id,
                "title": title,
                "artist": artist,
                "source": source,
                "quality": quality,
                "size_bytes": size_bytes,
                "bpm": bpm,
                "file_path": file_path,
                "downloaded_at": time.time(),
            }
        )
        _save(entries)


def delete_entry(entry_id: str) -> bool:
    with _lock:
        entries = _load()
        remaining = [e for e in entries if e.get("id") != entry_id]
        removed = [e for e in entries if e.get("id") == entry_id]
        if not removed:
            return False
        _save(remaining)

    _remove_files(removed[0])
    return True


def _remove_files(entry: dict) -> None:
    """Apaga a pasta do download, mas so se ela estiver dentro de downloads/."""
    file_path = entry.get("file_path")
    if not file_path:
        return
    job_dir = Path(file_path).resolve().parent
    downloads_root = DOWNLOAD_DIR.resolve()
    if job_dir != downloads_root and downloads_root in job_dir.parents:
        shutil.rmtree(job_dir, ignore_errors=True)


def prune(max_age_days: int = 0) -> int:
    """Tira do historico o que nao existe mais no disco e, se max_age_days > 0, apaga o que for mais antigo.

    Retorna quantas entradas sairam.
    """
    cutoff = time.time() - max_age_days * 24 * 3600 if max_age_days > 0 else None
    with _lock:
        entries = _load()
        keep, expired, missing = [], [], 0
        for e in entries:
            path = e.get("file_path")
            if path and not Path(path).exists():
                missing += 1
            elif cutoff is not None and e.get("downloaded_at", 0) < cutoff:
                expired.append(e)
            else:
                keep.append(e)
        if len(keep) != len(entries):
            _save(keep)

    for e in expired:
        _remove_files(e)
    return missing + len(expired)


def get_stats() -> dict:
    with _lock:
        entries = _load()

    total_bytes = sum(e["size_bytes"] for e in entries)
    week_ago = time.time() - 7 * 24 * 3600

    all_sorted = sorted(entries, key=lambda e: e["downloaded_at"], reverse=True)
    recent = [e for e in all_sorted if e["downloaded_at"] >= week_ago]

    return {
        "total_songs": len(entries),
        "total_gb": round(total_bytes / (1024 ** 3), 3),
        "recent_week": recent,
        "entries": all_sorted,
    }
