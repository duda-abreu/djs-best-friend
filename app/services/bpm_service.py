
import os
import tempfile
from pathlib import Path
from typing import Optional

import librosa
import numpy as np
import requests

_cache: dict[str, float] = {}

_SR = 22050
_HOP = 256


def _correct_octave_error(bpm: float) -> float:
    if 90 <= bpm <= 180:
        return bpm

    candidates = [bpm, bpm * 2, bpm * 1.5, bpm / 1.5, bpm / 2]
    in_range = [c for c in candidates if 90 <= c <= 180]
    if not in_range:
        return bpm
    return min(in_range, key=lambda c: abs(c - 120))


def _beat_track(y, sr) -> float:
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=_HOP)
    value = float(np.asarray(tempo).reshape(-1)[0])
    # o tempo do librosa vem em degraus de alguns bpm; a reta que passa pelas batidas e bem mais precisa
    times = librosa.frames_to_time(beats, sr=sr, hop_length=_HOP)
    if len(times) >= 8:
        seconds_per_beat = np.polyfit(np.arange(len(times)), times, 1)[0]
        if seconds_per_beat > 0:
            value = 60.0 / seconds_per_beat
    return round(_correct_octave_error(value), 1)


def estimate_from_url(
    cache_key: str, audio_url: str, suffix: str = ".mp3", max_bytes: Optional[int] = None
) -> Optional[float]:
    if cache_key in _cache:
        return _cache[cache_key]

    headers = {"Range": f"bytes=0-{max_bytes}"} if max_bytes else None
    resp = requests.get(audio_url, headers=headers, timeout=15)
    resp.raise_for_status()

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(resp.content)
        tmp_path = tmp.name

    try:
        y, sr = librosa.load(tmp_path, sr=_SR, mono=True, duration=30)
        bpm = _beat_track(y, sr)
        _cache[cache_key] = bpm
        return bpm
    finally:
        os.remove(tmp_path)


def estimate_from_file(cache_key: str, file_path: Path, offset: float = 0) -> Optional[float]:
    if cache_key in _cache:
        return _cache[cache_key]

    y, sr = librosa.load(str(file_path), sr=_SR, mono=True, offset=offset, duration=30)
    bpm = _beat_track(y, sr)
    _cache[cache_key] = bpm
    return bpm
