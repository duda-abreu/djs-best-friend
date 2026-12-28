"""BPM e tom (Camelot) de uma faixa.

Usa a previa oficial de 30s do Deezer quando acha a faixa la, senao um trecho do meio do audio do YouTube.
"""
import json
import logging
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Optional

import librosa
import numpy as np
import requests

from app.config import DOWNLOAD_DIR

log = logging.getLogger(__name__)

_SR = 22050
_HOP = 256

_NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def _combine(*profiles: list[float]) -> np.ndarray:
    return sum((np.array(p) - np.mean(p)) / np.std(p) for p in profiles)


# Krumhansl erra mais em tom maior e Temperley erra mais longe; juntos foram os mais equilibrados nos testes
_MAJOR = _combine(
    [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
    [5, 2, 3.5, 2, 4.5, 4, 2, 4.5, 2, 3.5, 1.5, 4],
)
_MINOR = _combine(
    [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
    [5, 2, 3.5, 4.5, 2, 4, 2, 4.5, 3.5, 2, 1.5, 4],
)
_MIN_KEY_CONFIDENCE = 0.6  # abaixo disso o tom erra demais, melhor nao mostrar

_CACHE_FILE = DOWNLOAD_DIR / "analysis.json"
_cache_lock = threading.Lock()
_cache: Optional[dict] = None


def correct_octave(bpm: float) -> float:
    if 90 <= bpm <= 180:
        return bpm
    candidates = [c for c in (bpm * 2, bpm * 1.5, bpm / 1.5, bpm / 2) if 90 <= c <= 180]
    return min(candidates, key=lambda c: abs(c - 120)) if candidates else bpm


def camelot(key: str) -> str:
    minor = key.endswith("m")
    root = _NOTES.index(key.removesuffix("m"))
    major_root = (root + 3) % 12 if minor else root
    return f"{(major_root * 7 + 7) % 12 + 1}{'A' if minor else 'B'}"


def load_audio(path: Path, offset: float = 0, duration: float = 30) -> np.ndarray:
    """Decodifica pelo ffmpeg, que le qualquer formato (mp3, m4a, webm...)."""

    def _decode(start: float) -> np.ndarray:
        cmd = ["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(duration), "-i", str(path)]
        cmd += ["-f", "f32le", "-ac", "1", "-ar", str(_SR), "-"]
        out = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=60, check=True).stdout
        return np.frombuffer(out, dtype=np.float32)

    y = _decode(offset)
    if offset and len(y) < 10 * _SR:  # faixa mais curta que o offset
        y = _decode(0)
    return y


def estimate_bpm(y: np.ndarray) -> Optional[float]:
    """Acha o andamento cuja pulsacao melhor casa com os ataques do trecho inteiro."""
    env = librosa.onset.onset_strength(y=y, sr=_SR, hop_length=_HOP)
    env = env - env.mean()
    if not np.any(np.abs(env) > 1e-6):
        return None
    times = np.arange(len(env)) * _HOP / _SR
    grid = np.arange(90, 180, 0.1)

    def _strength(multiple: int) -> np.ndarray:
        return np.abs(np.exp(-2j * np.pi * np.outer(grid * multiple / 60, times)) @ env)

    prior = np.exp(-0.5 * (np.log2(grid / 126) / 0.35) ** 2)
    score = (_strength(1) + _strength(2) + 0.5 * _strength(4)) * prior
    return round(float(grid[np.argmax(score)]), 1)


def estimate_key(y: np.ndarray) -> Optional[str]:
    """Tom estimado ("Am", "F#"...) ou None quando nao da pra confiar."""
    harmonic = librosa.effects.harmonic(y, margin=2)
    chroma = librosa.feature.chroma_cqt(y=harmonic, sr=_SR).mean(axis=1)

    spectrum = np.abs(
        librosa.cqt(
            y,
            sr=_SR,
            hop_length=2048,
            fmin=librosa.note_to_hz("C2"),
            n_bins=60,
            tuning=librosa.estimate_tuning(y=y, sr=_SR),
        )
    )
    db = np.maximum(librosa.amplitude_to_db(spectrum, ref=np.max) + 50, 0)
    floor = np.array([np.median(db[max(0, i - 6) : i + 7], axis=0) for i in range(60)])
    peaks = np.maximum(db - floor, 0).mean(axis=1).reshape(5, 12).sum(axis=0)

    if chroma.max() <= 0 or peaks.max() <= 0:
        return None
    profile = chroma / chroma.max() + peaks / peaks.max()
    if profile.std() < 1e-6:
        return None

    scores = []
    for root, note in enumerate(_NOTES):
        scores.append((np.corrcoef(np.roll(_MAJOR, root), profile)[0, 1], note))
        scores.append((np.corrcoef(np.roll(_MINOR, root), profile)[0, 1], f"{note}m"))
    confidence, key = max(scores)
    return key if confidence > _MIN_KEY_CONFIDENCE else None


def _result(bpm: Optional[float], key: Optional[str]) -> dict:
    return {"bpm": bpm, "key": key, "camelot": camelot(key) if key else None}


def analyze_file(path: Path, offset: float = 0, duration: float = 30) -> dict:
    y = load_audio(path, offset, duration)
    if len(y) < 5 * _SR:
        return _result(None, None)
    return _result(estimate_bpm(y), estimate_key(y))


def analyze_url(url: str, official_bpm: float = 0) -> dict:
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / "preview"
        path.write_bytes(resp.content)
        result = analyze_file(path)
    if official_bpm:
        result["bpm"] = round(correct_octave(official_bpm), 1)
    return result


def _load_cache() -> dict:
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _cache = {}
    return _cache


def get_cached(cache_key: str) -> Optional[dict]:
    with _cache_lock:
        return _load_cache().get(cache_key)


def _store(cache_key: str, result: dict) -> None:
    with _cache_lock:
        cache = _load_cache()
        cache[cache_key] = result
        tmp = _CACHE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        tmp.replace(_CACHE_FILE)


def analyze_track(source: str, track_id: str, title: str = "", artist: str = "", isrc: str = "") -> dict:
    from app.services import deezer_service, youtube_service

    cache_key = f"{source}:{track_id}"
    cached = get_cached(cache_key)
    if cached:
        return cached

    result = None
    if source == "spotify":
        try:
            match = deezer_service.find_track(title, artist, isrc)
            if match:
                result = analyze_url(match["preview"], match.get("bpm") or 0)
        except Exception:  # noqa: BLE001
            log.exception("falha ao analisar %s pelo Deezer, tentando YouTube", cache_key)

    if not result or not result["bpm"]:
        if source == "youtube":
            video_id = track_id
        else:
            video = youtube_service.match_video(title, artist)
            video_id = video["id"] if video else None
        if not video_id:
            return _result(None, None)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            result = analyze_file(youtube_service.download_light_audio(video_id, Path(tmp)), offset=60)

    if result["bpm"]:
        _store(cache_key, result)
    return result
