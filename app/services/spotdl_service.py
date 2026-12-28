import subprocess
import sys
from pathlib import Path

AUDIO_SUFFIXES = {".mp3", ".m4a", ".opus", ".webm", ".ogg"}


def find_audio(out_dir: Path) -> Path | None:
    return next((f for f in sorted(out_dir.iterdir()) if f.suffix.lower() in AUDIO_SUFFIXES), None)


def download_track(spotify_url: str, out_dir: Path, quality: str, timeout: float) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [sys.executable, "-m", "spotdl", "download", spotify_url]
    cmd += ["--output", str(out_dir / "{title}.{output-ext}")]
    if quality == "320k":
        cmd += ["--format", "mp3", "--bitrate", "320k"]
    else:  # original: m4a sem converter de novo
        cmd += ["--format", "m4a", "--bitrate", "disable"]

    result = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"spotdl falhou (código {result.returncode}): {detail[-2000:]}")

    path = find_audio(out_dir)
    if path is None:
        # o spotdl sai com codigo 0 mesmo quando falha, o motivo vem no stdout
        raise RuntimeError(f"spotdl não gerou nenhum arquivo: {result.stdout.strip()[-500:]}")
    return path
