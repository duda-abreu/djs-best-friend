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
