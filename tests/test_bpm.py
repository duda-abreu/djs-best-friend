import pytest

from app.services.bpm_service import _correct_octave_error


@pytest.mark.parametrize(
    "detected, expected",
    [
        (124.0, 124.0),
        (62.0, 124.0),
        (80.7, 121.05),
        (250.0, 125.0),
    ],
)
def test_correct_octave_error(detected, expected):
    assert _correct_octave_error(detected) == pytest.approx(expected)


def _click_track(path, bpm, seconds=30, sr=22050):
    import numpy as np
    import soundfile as sf

    y = np.zeros(int(seconds * sr), dtype=np.float32)
    burst = np.sin(2 * np.pi * 1000 * np.arange(int(0.03 * sr)) / sr) * np.exp(-np.arange(int(0.03 * sr)) / 200)
    for start in (np.arange(0, seconds, 60 / bpm) * sr).astype(int):
        end = min(start + len(burst), len(y))
        y[start:end] += burst[: end - start]
    sf.write(str(path), y, sr)


@pytest.mark.parametrize("bpm", [122, 128, 140])
def test_estimate_bpm_from_wav(tmp_path, bpm):
    from app.services.bpm_service import estimate_from_file

    wav = tmp_path / "click.wav"
    _click_track(wav, bpm)
    assert estimate_from_file(f"wav{bpm}", wav) == pytest.approx(bpm, abs=1.5)


def test_estimate_bpm_from_m4a(tmp_path):
    """As previas do iTunes sao .m4a; o librosa 1.x parou de ler esse formato."""
    import shutil
    import subprocess

    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg nao instalado")
    from app.services.bpm_service import estimate_from_file

    wav, m4a = tmp_path / "click.wav", tmp_path / "click.m4a"
    _click_track(wav, 126)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav), "-c:a", "aac", str(m4a)], check=True)
    assert estimate_from_file("m4a126", m4a) == pytest.approx(126, abs=1.5)
