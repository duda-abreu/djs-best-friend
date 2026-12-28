import json
import shutil
import subprocess
from pathlib import Path

import pytest

MIX_JS = Path(__file__).resolve().parent.parent / "app" / "static" / "mix.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node nao instalado")


def _js(expression):
    code = f"const m = require({json.dumps(str(MIX_JS))}); console.log(JSON.stringify({expression}))"
    out = subprocess.run(["node", "-e", code], capture_output=True, encoding="utf-8", check=True).stdout
    return json.loads(out)


def test_key_relation():
    pairs = [("8A", "8A"), ("8A", "8B"), ("8A", "9A"), ("12A", "1A"), ("8A", "9B"), ("8A", "3A"), ("8A", None)]
    assert _js(f"{json.dumps(pairs)}.map(([a, b]) => m.keyRelation(a, b))") == [
        "igual", "combina", "combina", "combina", "choca", "choca", None,
    ]


def test_match_uses_bpm_first_and_key_as_bonus():
    tracks = [
        {"bpm": 128, "camelot": "3A"},  # mesmo bpm, tom choca
        {"bpm": 126, "camelot": "8A"},  # perto, mesmo tom
        {"bpm": 127, "camelot": None},  # perto, sem tom
        {"bpm": 140, "camelot": "8A"},  # longe demais
        {"bpm": None, "camelot": "8A"},
    ]
    result = _js(f"{json.dumps(tracks)}.map((t) => m.matchTracks({{bpm: 128, camelot: '8A'}}, t))")
    assert result[3] is None and result[4] is None
    clash, same_key, no_key = result[:3]
    assert same_key["score"] < no_key["score"] < clash["score"]


def test_pitch_is_what_to_apply_on_the_other_track():
    # uma faixa de 125 precisa subir 2,4% pra chegar em 128
    assert _js("m.describeMatch(m.matchTracks({bpm: 128}, {bpm: 125}))") == "pitch +2.4%"
    assert _js("m.describeMatch(m.matchTracks({bpm: 128}, {bpm: 128}))") == "mesmo bpm"


def test_sort_and_filter():
    tracks = json.dumps([{"bpm": 130, "camelot": "10A"}, {"bpm": None}, {"bpm": 120, "camelot": "2B"}])
    assert _js(f"{tracks}.sort(m.SORTERS.bpm_asc).map((t) => t.bpm)") == [120, 130, None]
    assert _js(f"{tracks}.sort(m.SORTERS.bpm_desc).map((t) => t.bpm)") == [130, 120, None]
    assert _js(f"{tracks}.sort(m.SORTERS.camelot).map((t) => t.camelot || null)") == ["2B", "10A", None]
    assert _js(f"{tracks}.map((t) => m.inBpmRange(t, 125, 0))") == [True, False, False]
    assert _js(f"{tracks}.map((t) => m.inBpmRange(t, 0, 0))") == [True, True, True]
