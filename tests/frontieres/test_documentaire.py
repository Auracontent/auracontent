"""Style documentaire des épisodes longs (documentaire.py, 25/12/2026)."""
import cv2
import numpy as np
import pytest

from auracontent.channels.frontieres import documentaire as D
from auracontent.channels.frontieres import frames, lint, timeline


@pytest.fixture(autouse=True)
def _short_after():
    yield
    frames.configure("short")


def test_seulement_les_longs_recents():
    assert D.concerne({"format": "long"}, "2026-12-28")
    assert not D.concerne({"format": "long"}, "2026-12-23")          # épisodes déjà faits : inchangés
    assert not D.concerne({"format": "short"}, "2026-12-28") and not D.concerne({}, "2026-12-28")
    assert not D.concerne({"format": "long"}, None) and D.concerne({"format": "long", "style": "documentaire"}, None)


def test_voix_sans_musique_et_interprete_different():
    p = D.appliquer({"format": "long", "music": {"sections": [1]}, "bruitages": [1], "voice": {"name": "Orus", "rythme": "vivant"},
                     "paroles": {"x": {"file": "File:x.ogg"}}}, "2026-12-28")
    assert p["voice"]["name"] == "Charon" and "rythme" not in p["voice"] and p["music"] == {} and p["bruitages"] == []
    assert p["paroles"]["x"]["interprete"] != p["voice"]["name"]
    assert D.appliquer(p, "2026-12-28")["voice"] == p["voice"]       # deux passages : même direction
    old = {"format": "long", "music": {"a": 1}}
    assert D.appliquer(old, "2026-12-23") is old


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
