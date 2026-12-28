import logging
from pathlib import Path
from typing import Optional

from mutagen.id3 import ID3, TBPM, TIT2, TKEY, TPE1, ID3NoHeaderError
from mutagen.mp4 import MP4, MP4FreeForm

log = logging.getLogger(__name__)


def write_tags(path: Path, title: str, artist: str, bpm: Optional[float], key: Optional[str]) -> bool:
    """Grava bpm e tom no arquivo, e titulo/artista se ainda nao tiver. So mp3 e m4a."""
    suffix = path.suffix.lower()
    if suffix == ".mp3":
        try:
            tags = ID3(path)
        except ID3NoHeaderError:
            tags = ID3()
        if title and "TIT2" not in tags:
            tags.add(TIT2(encoding=3, text=title))
        if artist and "TPE1" not in tags:
            tags.add(TPE1(encoding=3, text=artist))
        if bpm:
            tags.setall("TBPM", [TBPM(encoding=3, text=str(round(bpm)))])
        if key:
            tags.setall("TKEY", [TKEY(encoding=3, text=key)])
        tags.save(path)
        return True

    if suffix == ".m4a":
        audio = MP4(path)
        if audio.tags is None:
            audio.add_tags()
        if title and "\xa9nam" not in audio.tags:
            audio.tags["\xa9nam"] = title
        if artist and "\xa9ART" not in audio.tags:
            audio.tags["\xa9ART"] = artist
        if bpm:
            audio.tags["tmpo"] = [round(bpm)]
        if key:
            audio.tags["----:com.apple.iTunes:initialkey"] = [MP4FreeForm(key.encode())]
        audio.save()
        return True

    log.info("sem suporte a tags em %s", path.name)
    return False
