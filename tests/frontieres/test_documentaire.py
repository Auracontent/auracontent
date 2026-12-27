"""Style documentaire des épisodes longs (documentaire.py, 25/12/2026)."""
import wave

import cv2
import numpy as np
import pytest

from auracontent.channels.frontieres import documentaire as D
from auracontent.channels.frontieres import frames, lint, score, timeline
from auracontent.channels.frontieres.palettes import infer_region


@pytest.fixture(autouse=True)
def _short_after():
    yield
    frames.configure("short")


def test_seulement_les_longs_recents():
    assert D.concerne({"format": "long"}, "2026-12-28")
    assert not D.concerne({"format": "long"}, "2026-12-23")          # épisodes déjà faits : inchangés
    assert not D.concerne({"format": "short"}, "2026-12-28") and not D.concerne({}, "2026-12-28")
    assert not D.concerne({"format": "long"}, None) and D.concerne({"format": "long", "style": "documentaire"}, None)


def test_voix_sans_bruitage_et_interprete_different():
    p = D.appliquer({"format": "long", "music": {"sections": [1]}, "bruitages": [1], "voice": {"name": "Orus", "rythme": "vivant"},
                     "paroles": {"x": {"file": "File:x.ogg"}}}, "2026-12-28")
    assert p["voice"]["name"] == "Charon" and "rythme" not in p["voice"] and p["bruitages"] == []
    assert p["paroles"]["x"]["interprete"] != p["voice"]["name"]
    assert D.appliquer(p, "2026-12-28")["voice"] == p["voice"]       # deux passages : même direction
    old = {"format": "long", "music": {"a": 1}}
    assert D.appliquer(old, "2026-12-23") is old


def _plan(**kw):
    lines = [{"text": f"Phrase {i} à Tombouctou."} for i in range(20)]
    lines[10]["repere"] = "La suite"
    return {"format": "long", "style": "documentaire", "title": "t", "lines": lines, **kw}


def test_musique_de_la_region():
    p = D.appliquer(_plan())
    assert p["music"]["region"] == "sahel"                            # devinée d'après le texte
    assert [s[:2] for s in p["music"]["sections"]] == [[0, "L3.end"], ["L9.end", "L12.end"], ["L17.end", "fin"]]
    assert D.appliquer(p)["music"] == p["music"]
    q = D.appliquer(_plan(music={"region": "ethiopie", "sections": [[0, "L2", "mineur", 4.0, 0]], "hits": [["L3", 1]]}))
    assert q["music"] == {"region": "ethiopie", "sections": [[0, "L2", "mineur", 4.0, 0]]}
    off = D.appliquer(_plan(music=False))
    assert off["music"] is False and D.appliquer(off)["music"] is False
    bad = lint.check(_plan(music={"region": "mars"}), [], None, "2026-12-28")[0]
    assert any(e.startswith("[musique]") for e in bad)


@pytest.mark.parametrize("texte,region", [
    ("Mandela est jugé à Pretoria, en Afrique du Sud.", "australe"), ("Nkrumah parle à Accra.", "golfe"),
    ("Thomas Sankara, à Ouagadougou.", "sahel"), ("À Port-Saïd, Nasser attend.", "nord"), ("Lumumba, à Léopoldville.", "centre")])
def test_region_du_xxe_siecle(texte, region):
    assert infer_region({"title": "t", "lines": [{"text": texte}]}) == region


@pytest.mark.parametrize("music", [None, False])
def test_mixage(tmp_path, music):
    """Musique dans ses passages, silence hors d'eux et sous les vraies voix ; `false` : aucune musique."""
    plan = D.appliquer(_plan(**({} if music is None else {"music": music})))
    lines = [(0.25 + 3 * i, 0.25 + 3 * i + 2, "Phrase.") for i in range(20)]
    tl = timeline.Timeline(plan=plan, lines=lines, vo_end=59.0)
    tl.paroles = [(33.25, 35.25, "x", "…")]                           # phrase 11 : voix d'archives
    (tmp_path / "voice").mkdir()
    with wave.open(str(tmp_path / "voice" / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\0\0" * 24000 * 59)
    assert score.build(tmp_path, tl, [], []).exists()
    if music is False:
        assert not (tmp_path / "build" / "music.wav").exists(); return
    with wave.open(str(tmp_path / "build" / "music.wav")) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float)[::2]
    niv = lambda a, b: np.sqrt(np.mean(x[int(a * score.SR):int(b * score.SR)] ** 2))   # noqa: E731
    assert niv(3, 9) > 20 * niv(18, 26)                               # ouverture / récit sans musique
    assert niv(3, 9) > 20 * niv(34, 35.2)                             # vraie voix seule


def _regles(shots, **kw):
    plan = {"format": "long", "title": "t", "lines": [{"text": "Une phrase."}], "note_voix_archives": "rien", **kw}
    return {e.split("]")[0][1:] for e in lint.check(plan, shots, None, "2026-12-28")[0]}


def test_controles():
    def im(k, d=8.0):
        return {"type": "image", "image": f"a{k}", "keys": [[0, .5, .5, .9], [1, .5, .5, .7]], "t0": k * d, "t1": (k + 1) * d}
    ok = _regles([im(k) for k in range(6)])
    assert not ok & {"sobriete", "carte", "lenteur", "legende", "voix", "relief", "ouverture"}
    assert "sobriete" in _regles([im(0), {"type": "card", "t0": 8, "t1": 12}])
    assert "sobriete" in _regles([im(0), {"type": "sign", "t0": 8, "t1": 12}])
    assert "carte" in _regles([im(0), im(1), {"type": "map", "t0": 16, "t1": 22}])
    assert "carte" not in _regles([im(0), im(1), {"type": "map", "pourquoi": "deux fleuves", "t0": 16, "t1": 22}])
    assert "lenteur" in _regles([im(k, 3.0) for k in range(6)])
    assert "legende" in _regles([im(0)], labels=[{"text": "LÉOPOLDVILLE · 1960"}])
    assert "voix" in _regles([im(0)], note_voix_archives="")


def test_image_nue_dans_son_format(tmp_path):
    ep = tmp_path / "2026-12-28-essai"
    (ep / "img").mkdir(parents=True)
    rgb = np.zeros((900, 600, 3), np.uint8); rgb[..., 2] = np.linspace(20, 250, 600).astype(np.uint8)
    cv2.imwrite(str(ep / "img" / "p.jpg"), rgb)
    plan = D.appliquer({"format": "long", "lines": [{"text": "Une phrase."}], "shots": [
        {"type": "image", "image": "p", "cadre": "entier", "keys": [[0, .5, .5, 1.0]], "from": 0, "to": "fin"}]}, "2026-12-28")
    tl = timeline.Timeline(plan=plan, lines=[(0.25, 6.0, "Une phrase.")], vo_end=6.0)
    r = frames.Renderer(ep, tl)
    f = r.frame(90).astype(int)
    assert f.shape == (1080, 1920, 3) and abs(f[..., 0] - f[..., 2]).max() <= 1        # noir et blanc
    assert f[:, :500].mean() < 6 and f[:, 700:1220].mean() > 40                       # portrait entier, sur noir
    assert r.frame(tl.nframes - 1).mean() < 6                                         # fin au noir, sans carton
