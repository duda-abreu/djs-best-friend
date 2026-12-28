import shutil
import subprocess

import numpy as np
import pytest

from app.services import analysis_service as analysis

SR = 22050
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg nao instalado")


def _clicks(bpm, seconds=30):
    y = np.zeros(int(seconds * SR), dtype=np.float32)
    n = np.arange(int(0.03 * SR))
    burst = np.sin(2 * np.pi * 1000 * n / SR) * np.exp(-n / 200)
    for start in (np.arange(0, seconds, 60 / bpm) * SR).astype(int):
        end = min(start + len(burst), len(y))
        y[start:end] += burst[: end - start]
    return y


def _progression(*chords, seconds=30):
    """Acordes em sequencia; cada nota e o numero midi."""
    t = np.arange(int(seconds / len(chords) * SR)) / SR
    parts = []
    for chord in chords:
        freqs = [440 * 2 ** ((note - 69) / 12) for note in chord]
        parts.append(sum(np.sin(2 * np.pi * f * h * t) / h for f in freqs for h in (1, 2, 3)))
    return (np.concatenate(parts) / 10).astype(np.float32)


@pytest.mark.parametrize("detected, expected", [(124.0, 124.0), (62.0, 124.0), (80.7, 121.05), (250.0, 125.0)])
def test_correct_octave(detected, expected):
    assert analysis.correct_octave(detected) == pytest.approx(expected)


@pytest.mark.parametrize("key, code", [("Am", "8A"), ("C", "8B"), ("Em", "9A"), ("F#m", "11A"), ("G#m", "1A"), ("E", "12B")])
def test_camelot(key, code):
    assert analysis.camelot(key) == code


@pytest.mark.parametrize("bpm", [122, 128, 140])
def test_bpm(bpm):
    assert analysis.estimate_bpm(_clicks(bpm)) == pytest.approx(bpm, abs=0.3)


def test_key():
    # Am Dm E Am, depois C F G C
    assert analysis.estimate_key(_progression((57, 60, 64), (50, 53, 57), (52, 56, 59), (57, 60, 64))) == "Am"
    assert analysis.estimate_key(_progression((60, 64, 67), (53, 57, 60), (55, 59, 62), (60, 64, 67))) == "C"


def test_silence_has_no_bpm_or_key():
    silence = np.zeros(SR * 30, dtype=np.float32)
    assert analysis.estimate_bpm(silence) is None
    assert analysis.estimate_key(silence) is None


@needs_ffmpeg
@pytest.mark.parametrize("codec, name", [("aac", "a.m4a"), ("libmp3lame", "a.mp3")])
def test_analyzes_and_tags_real_formats(tmp_path, codec, name):
    import mutagen

    from app.services import tag_service

    path = tmp_path / name
    cmd = ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", codec, str(path)]
    subprocess.run(cmd, input=_clicks(126).tobytes(), check=True)

    # offset maior que a faixa tem que cair pro comeco
    assert analysis.analyze_file(path, offset=60)["bpm"] == pytest.approx(126, abs=0.3)

    assert tag_service.write_tags(path, "titulo", "artista", 126.0, "Am")
    tags = mutagen.File(path).tags
    if name.endswith("mp3"):
        assert (str(tags["TBPM"]), str(tags["TKEY"]), str(tags["TIT2"])) == ("126", "Am", "titulo")
    else:
        assert tags["tmpo"] == [126]
        assert bytes(tags["----:com.apple.iTunes:initialkey"][0]) == b"Am"


def test_track_analysis_is_cached_on_disk(monkeypatch):
    from app.services import deezer_service

    calls = []
    monkeypatch.setattr(deezer_service, "find_track", lambda *a: {"preview": "x", "bpm": 0})
    monkeypatch.setattr(
        analysis, "analyze_url", lambda *a: calls.append(1) or {"bpm": 124.0, "key": "Am", "camelot": "8A"}
    )
    first = analysis.analyze_track("spotify", "id1", "t", "a")
    monkeypatch.setattr(analysis, "_cache", None)  # como se o app tivesse reiniciado
    assert analysis.analyze_track("spotify", "id1", "t", "a") == first
    assert len(calls) == 1
