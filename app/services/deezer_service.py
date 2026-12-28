import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests

log = logging.getLogger(__name__)

_API_URL = "https://api.deezer.com"

# playlists editoriais do Deezer (editor de dance/EDM), atualizadas toda semana
_PLAYLISTS = {
    "fresh house": 6090195324,
    "tech house": 10738860742,
    "melodic techno": 2021502402,
    "techno tunnel": 1275756721,
}

_RECENT_DAYS = 45
_CACHE_TTL_SECONDS = 3600

_FEAT_RE = re.compile(r"\s*[(\[]\s*(feat\.?|ft\.?|with)\s[^)\]]*[)\]]", re.I)
_MIX_RE = re.compile(r"^(.*?)\s*[(\[]([^)\]]*\b(mix|remix|edit|dub|version|rework|vip)\b[^)\]]*)[)\]]\s*$", re.I)

_cache: dict = {"at": 0.0, "tracks": []}


def _split_title(raw: str) -> tuple[str, str]:
    title = _FEAT_RE.sub("", raw).strip()
    match = _MIX_RE.match(title)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return title, ""


def _fetch_playlist(playlist_id: int) -> list[dict]:
    try:
        resp = requests.get(f"{_API_URL}/playlist/{playlist_id}/tracks", params={"limit": 100}, timeout=15)
        resp.raise_for_status()
        return resp.json().get("data", [])
    except Exception:  # noqa: BLE001
        log.exception("falha ao buscar playlist %s do Deezer", playlist_id)
        return []


def _fetch_details(track_id: int) -> dict:
    try:
        resp = requests.get(f"{_API_URL}/track/{track_id}", timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception:  # noqa: BLE001
        log.exception("falha ao buscar faixa %s do Deezer", track_id)
        return {}


def find_track(title: str, artist: str, isrc: str = "") -> dict | None:
    """Acha a mesma gravacao no Deezer (pelo ISRC ou por titulo e artista), so se ela tiver previa."""
    if isrc:
        resp = requests.get(f"{_API_URL}/track/isrc:{isrc}", timeout=10)
        resp.raise_for_status()
        track = resp.json()
        if track.get("preview"):
            return track

    main_artist = artist.split(",")[0].strip()
    if not title or not main_artist:
        return None
    query = 'artist:"{}" track:"{}"'.format(main_artist.replace('"', " "), title.replace('"', " "))
    resp = requests.get(f"{_API_URL}/search", params={"q": query, "limit": 5}, timeout=10)
    resp.raise_for_status()
    for track in resp.json().get("data", []):
        same_title = track["title"].lower() == title.lower()
        if same_title and track["artist"]["name"].lower() == main_artist.lower() and track.get("preview"):
            return track
    return None


def get_top_tracks(limit: int = 100) -> list[dict]:
    """Faixas que entraram nas playlists editoriais nos ultimos 45 dias, das mais populares pras menos.

    Cacheado por 1h.
    """
    if _cache["tracks"] and time.time() - _cache["at"] < _CACHE_TTL_SECONDS:
        return _cache["tracks"][:limit]

    with ThreadPoolExecutor(max_workers=len(_PLAYLISTS)) as executor:
        playlists = list(executor.map(_fetch_playlist, _PLAYLISTS.values()))

    by_id: dict[int, dict] = {}
    for tracks in playlists:
        for t in tracks:
            if t.get("id") and t.get("readable", True):
                by_id.setdefault(t["id"], t)

    cutoff = time.time() - _RECENT_DAYS * 86400
    recent = [t for t in by_id.values() if (t.get("time_add") or 0) >= cutoff]
    pool = recent if len(recent) >= 20 else list(by_id.values())
    pool.sort(key=lambda t: t.get("rank", 0), reverse=True)
    pool = pool[:limit]

    with ThreadPoolExecutor(max_workers=8) as executor:
        details = list(executor.map(_fetch_details, [t["id"] for t in pool]))

    result = []
    for t, d in zip(pool, details):
        title, mix = _split_title(t["title"])
        artists = [c["name"] for c in d.get("contributors", []) if c.get("name")] or [t["artist"]["name"]]
        result.append(
            {
                "title": title,
                "mix": mix,
                "artists": artists,
                "bpm": round(d["bpm"]) if d.get("bpm") else None,  # o Deezer quase sempre manda 0
            }
        )

    if result:
        _cache.update(at=time.time(), tracks=result)
    log.info("deezer: %d faixas nas playlists, %d recentes, %d selecionadas", len(by_id), len(recent), len(result))
    return result
