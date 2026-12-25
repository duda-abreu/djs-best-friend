import pytest

from app.services.deezer_service import _split_title


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Mi Amor", ("Mi Amor", "")),
        ("Mi Amor (Extended Mix)", ("Mi Amor", "Extended Mix")),
        ("Azadi (feat. Someone)", ("Azadi", "")),
        ("Track (feat. A) (Artbat Remix)", ("Track", "Artbat Remix")),
        ("Track [Dub]", ("Track", "Dub")),
        ("Track (Live)", ("Track (Live)", "")),
    ],
)
def test_split_title(raw, expected):
    assert _split_title(raw) == expected
