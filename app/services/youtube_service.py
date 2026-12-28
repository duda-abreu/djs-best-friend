import time
from pathlib import Path
from typing import Optional

import yt_dlp

from app.services.spotdl_service import find_audio


# o yt-dlp so usa o deno por padrao; sem um runtime js o YouTube esconde formatos
_JS_RUNTIMES = {"deno": {}, "node": {}}


def _download(url: str, opts: dict, attempts: int = 3) -> None:
    """O YouTube responde 403 de vez em quando; pedir o link de novo resolve."""
    for attempt in range(1, attempts + 1):
        try:
            with yt_dlp.YoutubeDL({**opts, "js_runtimes": _JS_RUNTIMES}) as ydl:
                ydl.download([url])
            return
        except yt_dlp.utils.DownloadError as exc:
            if attempt == attempts or "403" not in str(exc):
                raise
            time.sleep(attempt)


def match_video(title: str, artist: str) -> Optional[dict]:
    results = search_videos(f"{title} {artist}", limit=1)
    return results[0] if results else None


def download_light_audio(video_id: str, out_dir: Path) -> Path:
    """Baixa o audio mais leve do video, so pra analise. Recortar pelo ffmpeg falhava em boa parte dos videos."""
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "format": "worstaudio[ext=m4a]/worstaudio/worst",
        "outtmpl": str(out_dir / "clip.%(ext)s"),
        "noplaylist": True,
        "socket_timeout": 15,
        "match_filter": yt_dlp.utils.match_filter_func("duration <= 1200"),  # sets longos ficam sem bpm
    }
    _download(f"https://www.youtube.com/watch?v={video_id}", opts)

    path = next((f for f in out_dir.iterdir() if f.is_file()), None)
    if path is None:
        raise RuntimeError("não foi possível baixar o áudio pra estimar o bpm")
    return path


def search_videos(query: str, limit: int = 10) -> list[dict]:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)

    entries = info.get("entries", []) if info else []
    return [
        {
            "source": "youtube",
            "id": entry["id"],
            "title": entry.get("title", "sem título"),
            "artist": entry.get("uploader", ""),
            "album": "",
            "duration_ms": (entry.get("duration") or 0) * 1000,
            "thumbnail": entry.get("thumbnails", [{}])[-1].get("url") if entry.get("thumbnails") else None,
            "url": f"https://www.youtube.com/watch?v={entry['id']}",
        }
        for entry in entries
        if entry
    ]


def download_audio(video_url: str, out_dir: Path, quality: str, timeout: float) -> Path:
    deadline = time.monotonic() + timeout

    def _check_deadline(_progress: dict) -> None:
        if time.monotonic() > deadline:
            raise TimeoutError("tempo esgotado")

    out_dir.mkdir(parents=True, exist_ok=True)
    outtmpl = str(out_dir / "%(title)s.%(ext)s")

    opts = {
        "quiet": True,
        "no_warnings": True,
        # m4a primeiro: rekordbox e cdj nao abrem webm/opus
        "format": "bestaudio[ext=m4a]/bestaudio/best",
        "outtmpl": outtmpl,
        "noplaylist": True,
        "noprogress": True,
        "socket_timeout": 20,
        "progress_hooks": [_check_deadline],
    }

    if quality == "mp3_320":
        opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }
        ]

    _download(video_url, opts)

    path = find_audio(out_dir)
    if path is None:
        raise RuntimeError("download do YouTube não gerou nenhum arquivo")
    return path
