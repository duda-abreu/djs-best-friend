import re

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.services import jobs

router = APIRouter(prefix="/api/download", tags=["download"])


_REF_PATTERNS = {
    "spotify": re.compile(r"https://open\.spotify\.com/(intl-\w+/)?track/\w+(\?\S*)?"),
    "youtube": re.compile(r"https://www\.youtube\.com/watch\?v=[\w-]{11}"),
}
_QUALITIES = {"spotify": ("original", "320k"), "youtube": ("original", "mp3_320")}


class DownloadRequest(BaseModel):
    source: str  # "spotify" | "youtube"
    ref: str  # url da faixa/video
    quality: str = "original"  # ou "320k" (spotify) / "mp3_320" (youtube)
    title: str = ""
    artist: str = ""


@router.post("")
def start_download(req: DownloadRequest, background_tasks: BackgroundTasks):
    if req.source not in ("spotify", "youtube"):
        raise HTTPException(400, f"fonte inválida: {req.source}")
    if not _REF_PATTERNS[req.source].fullmatch(req.ref):
        raise HTTPException(400, "link da faixa inválido")
    if req.quality not in _QUALITIES[req.source]:
        raise HTTPException(400, f"qualidade inválida: {req.quality}")

    job = jobs.create_job(req.source, req.title, req.artist)
    background_tasks.add_task(jobs.run_job, job.id, req.source, req.ref, req.quality)
    return {"job_id": job.id, "status": job.status}


@router.get("/{job_id}/status")
def download_status(job_id: str):
    job = jobs.get_job(job_id)
    if job is None:
        raise HTTPException(404, "job não encontrado")
    return {"job_id": job.id, "status": job.status, "error": job.error, "bpm": job.bpm, "camelot": job.camelot}


@router.get("/{job_id}/file")
def download_file(job_id: str):
    job = jobs.get_job(job_id)
    if job is None:
        raise HTTPException(404, "job não encontrado")
    if job.status != "done" or job.file_path is None:
        raise HTTPException(409, f"job ainda não concluído (status={job.status})")
    return FileResponse(job.file_path, filename=job.file_path.name)
