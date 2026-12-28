import logging
import re
import shutil
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.config import DOWNLOAD_DIR
from app.services import analysis_service, history_service, spotdl_service, tag_service, youtube_service

log = logging.getLogger(__name__)

DOWNLOAD_TIMEOUT_SECONDS = 240
_TIMEOUT_MESSAGE = (
    "download demorou demais e foi cancelado — confira se o ffmpeg "
    "está instalado e no PATH (feche e reabra o terminal depois de instalar)"
)
_slots = threading.BoundedSemaphore(4)


@dataclass
class Job:
    id: str
    source: str
    title: str = ""
    artist: str = ""
    status: str = "pending"  # pending -> downloading -> done -> error
    file_path: Optional[Path] = None
    bpm: Optional[float] = None
    camelot: Optional[str] = None
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)


_jobs: dict[str, Job] = {}


def create_job(source: str, title: str, artist: str) -> Job:
    job = Job(id=uuid.uuid4().hex[:12], source=source, title=title, artist=artist)
    _jobs[job.id] = job
    return job


def get_job(job_id: str) -> Optional[Job]:
    return _jobs.get(job_id)


def _analyze(source: str, ref: str, path: Path) -> dict:
    """Reaproveita a analise que a busca ja fez; se nao tiver, analisa o arquivo baixado."""
    track_id = re.split(r"[/=]", ref.split("?si=")[0])[-1]
    cached = analysis_service.get_cached(f"{source}:{track_id}")
    if cached and cached["bpm"]:
        return cached
    return analysis_service.analyze_file(path, offset=60)


def run_job(job_id: str, source: str, ref: str, quality: str) -> None:
    job = _jobs[job_id]
    job_dir = DOWNLOAD_DIR / job_id
    with _slots:
        job.status = "downloading"
        log.info("job %s: iniciando download (source=%s, ref=%s, quality=%s)", job_id, source, ref, quality)
        try:
            download = spotdl_service.download_track if source == "spotify" else youtube_service.download_audio
            file_path = download(ref, job_dir, quality, DOWNLOAD_TIMEOUT_SECONDS)
            log.info("job %s: download concluido em %s", job_id, file_path)

            analysis = {"bpm": None, "key": None, "camelot": None}
            try:
                analysis = _analyze(source, ref, file_path)
                tag_service.write_tags(file_path, job.title, job.artist, analysis["bpm"], analysis["key"])
            except Exception:  # noqa: BLE001
                log.exception("job %s: falha ao analisar ou gravar tags", job_id)

            job.bpm = analysis["bpm"]
            job.camelot = analysis["camelot"]
            history_service.add_entry(
                entry_id=job.id,
                title=job.title,
                artist=job.artist,
                source=source,
                quality=quality,
                size_bytes=file_path.stat().st_size,
                bpm=job.bpm,
                file_path=str(file_path),
                camelot=job.camelot,
            )
            job.file_path = file_path
            job.status = "done"
        except Exception as exc:  # noqa: BLE001
            log.exception("job %s: falhou", job_id)
            shutil.rmtree(job_dir, ignore_errors=True)
            job.error = _TIMEOUT_MESSAGE if _is_timeout(exc) else str(exc)
            job.status = "error"


def _is_timeout(exc: Exception) -> bool:
    return isinstance(exc, (subprocess.TimeoutExpired, TimeoutError)) or "tempo esgotado" in str(exc)
