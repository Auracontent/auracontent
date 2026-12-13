"""Vrais sons (Freesound) : seulement CC0 et CC BY, notes accordées, vrais sons joués à la place des sons calculés."""
import json
import subprocess

import numpy as np
import pytest

from auracontent.channels.frontieres import lint, score, sons, timeline


@pytest.mark.parametrize("raw, ok", [
    ("Creative Commons 0", "CC0"), ("http://creativecommons.org/publicdomain/zero/1.0/", "CC0"),
    ("Attribution", "CC BY"), ("https://creativecommons.org/licenses/by/4.0/", "CC BY 4.0"),
    ("Attribution NonCommercial", None), ("https://creativecommons.org/licenses/by-nc/4.0/", None),
    ("Sampling+", None), ("https://creativecommons.org/licenses/by-nd/4.0/", None), ("", None),
])
def test_licences(raw, ok):
    assert sons.licence(raw) == ok


def _ogg(path, expr, dur):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=44100:d={dur}",
                    "-c:a", "libvorbis", str(path)], check=True)


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.setattr(sons, "LIB", tmp_path)
    sons._load.cache_clear()
    _ogg(tmp_path / "kora/1.ogg", "0.8*sin(2*PI*220*t)*exp(-3*t)", 1.5)
    _ogg(tmp_path / "djembe_basse/2.ogg", "0.9*sin(2*PI*80*t)*exp(-12*t)", 0.6)
    _ogg(tmp_path / "feu/3.ogg", "0.3*(random(0)-0.5)", 4)
    cat = {"kora": [{"id": 1, "auteur": "Ali", "licence": "CC BY 4.0", "fichier": "kora/1.ogg", "hz": 220.0}],
           "djembe_basse": [{"id": 2, "auteur": "Bob", "licence": "CC0", "fichier": "djembe_basse/2.ogg"}],
           "feu": [{"id": 3, "auteur": "Cid", "licence": "CC BY 3.0", "fichier": "feu/3.ogg"}]}
    (tmp_path / "catalogue.json").write_text(json.dumps(cat))
    yield sons.Library()
    sons._load.cache_clear()


def test_hauteur_mesuree():
    t = np.arange(int(0.5 * sons.SR)) / sons.SR
    f0, conf = sons.pitch(np.sin(2 * np.pi * 196 * t) * np.exp(-2 * t))
    assert abs(f0 - 196) < 2 and conf > 0.8


def test_note_accordee(lib):
    y = lib.note("kora", 330.0, 1.0)                     # 220 Hz -> 330 Hz : une quinte au-dessus
    f0, _ = sons.pitch(y)
    assert abs(f0 - 330) < 6
    assert lib.note("absent", 300, 1) is None and lib.hit("absent", 1) is None


def test_bruitage_boucle_et_fondu(lib):
    y = lib.ambience("feu", 10.0, 0.5)
    assert len(y) == 10 * sons.SR and abs(y[0]) < 1e-3 and abs(y[-1]) < 1e-3


def test_vrais_sons_dans_la_musique_et_credits(lib):
    lines = [(timeline.LEAD_IN + 4 * i, timeline.LEAD_IN + 4 * i + 3.5, f"P{i}.") for i in range(3)]
    plan = {"title": "Mansa Moussa", "music": {"region": "sahel", "sections": [[0, "fin", "mineur", 4.0, 2]]},
            "bruitages": [{"son": "feu", "de": "L1", "a": "L2", "niveau": 0.3}]}
    tl = timeline.Timeline(plan=plan, lines=lines, vo_end=lines[-1][1]); tl.words = timeline.split_words(tl.lines)
    mus, sfx = score.compose(tl, [], [], library=lib)
    assert np.isfinite(mus).all()
    assert {k.split("/")[0] for k in lib.used} >= {"kora", "djembe_basse", "feu"}
    assert lib.credits() == ["Ali (CC BY 4.0)", "Cid (CC BY 3.0)"]       # le CC0 (Bob) n'est pas cité
    assert np.abs(sfx[int(tl.t("L1@0.5") * sons.SR):int(tl.t("L1@0.6") * sons.SR)]).max() > 0.01


def test_recherche_refuse_les_licences_interdites(monkeypatch, tmp_path):
    monkeypatch.setattr(sons, "LIB", tmp_path)
    monkeypatch.setenv("FREESOUND_API_KEY", "k")
    res = {"results": [{"id": 9, "license": "Attribution NonCommercial", "num_downloads": 9, "avg_rating": 5},
                       {"id": 8, "license": "Creative Commons 0", "num_downloads": 1, "avg_rating": 3}]}

    class R:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return res
    monkeypatch.setattr(sons.requests, "get", lambda *a, **k: R())
    assert [s["id"] for s in sons.search("djembe_basse")] == [8]


def test_bruitage_inconnu_refuse():
    shots = [{"type": "map", "t0": 0, "t1": 5}]
    errors, _ = lint.check({"title": "Un titre", "lines": [], "bruitages": [{"son": "dragon"}]}, shots)
    assert any("[bruitage]" in e for e in errors)
