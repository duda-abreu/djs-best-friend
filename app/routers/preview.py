import logging

from fastapi import APIRouter, HTTPException, Query

from app.services import analysis_service, history_service, spotify_search, youtube_service

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["preview"])


@router.get("/analyze")
def analyze(
    source: str = Query(pattern="^(spotify|youtube)$"),
    id: str = Query(pattern=r"^[\w-]{5,40}$"),
    title: str = Query(default=""),
    artist: str = Query(default=""),
    isrc: str = Query(default="", pattern=r"^[A-Za-z0-9-]{0,20}$"),
):
    try:
        return analysis_service.analyze_track(source, id, title, artist, isrc)
    except Exception as exc:  # noqa: BLE001
        log.exception("falha ao analisar %s:%s", source, id)
        raise HTTPException(500, f"não foi possível analisar a faixa: {exc}") from exc


@router.get("/match")
def match(title: str = Query(...), artist: str = Query(...)):
    video = youtube_service.match_video(title, artist)
    if video is None:
        log.warning("nenhum vídeo encontrado pra prévia: title=%s artist=%s", title, artist)
        raise HTTPException(404, "nenhum vídeo encontrado pra prévia")
    return video


@router.get("/trending")
def trending(limit: int = Query(default=10, ge=1, le=50)):
    try:
        return spotify_search.get_trending_tracks(limit=limit)
    except RuntimeError as exc:
        raise HTTPException(500, str(exc)) from exc


@router.get("/history")
def history():
    return history_service.get_stats()


@router.delete("/history/{entry_id}")
def delete_history_entry(entry_id: str):
    removed = history_service.delete_entry(entry_id)
    if not removed:
        raise HTTPException(404, "entrada não encontrada")
    return {"removed": True}
