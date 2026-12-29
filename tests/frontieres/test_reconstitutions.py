"""Reconstitutions générées (Cloudflare Workers AI) et ambiances des archives (fx.atmo)."""
import base64
import io
import json

import numpy as np
import pytest
from PIL import Image

from auracontent.channels.frontieres import lint, reconstitutions, timeline
from tests.frontieres.test_frontieres import _episode

FICHE = {"sujet": "Le palais d'Abomey incendié, 1892",
         "prompt": "the royal palace compound of Abomey burning at night, long low walls of red earth",
         "connu": "les palais sont incendiés avant le départ du roi ; murs de terre rouge",
         "invente": "l'angle de vue, la nuit",
         "sources": ["https://whc.unesco.org/fr/list/323/"]}


def _shots(kind="reconstitution", t1=10, extra=()):
    return [{"type": "image", "image": "a", "keys": [[0, .5, .5, .6]], "t0": 0, "t1": 40},
            {"type": kind, "image": "feu", "keys": [[0, .5, .5, .9]], "t0": 40, "t1": 40 + t1}, *extra]


def _errs(plan, shots):
    errors, _ = lint.check(plan, shots, None)
    return [e for e in errors if e.startswith(("[reconstitution]", "[atmo]"))]


def test_fiche_complete_et_etiquette_obligatoires():
    assert _errs({"reconstitutions": {"feu": FICHE}}, _shots()) == []
    incomplete = {k: v for k, v in FICHE.items() if k != "invente"}
    assert any("incomplète" in e for e in _errs({"reconstitutions": {"feu": incomplete}}, _shots()))
    assert any("pas de fiche" in e for e in _errs({}, _shots()))
    assert any("sans l'étiquette" in e for e in _errs({"reconstitutions": {"feu": FICHE}}, _shots("image")))
    both = {"reconstitutions": {"feu": FICHE}, "images": {"feu": "File:X.jpg"}}
    assert any("à la fois" in e for e in _errs(both, _shots()))


def test_jamais_une_fausse_photo_ni_un_visage_invente():
    photo = dict(FICHE, prompt=FICHE["prompt"] + ", photorealistic")
    assert any("photographie" in e for e in _errs({"reconstitutions": {"feu": photo}}, _shots()))
    roi = dict(FICHE, personnage="Béhanzin", prompt="close-up portrait of the king")
    assert any("gros plan" in e for e in _errs({"reconstitutions": {"feu": roi}}, _shots()))
    assert "silhouette" in reconstitutions.full_prompt(dict(FICHE, personnage="Béhanzin"))
    assert "engraving" in reconstitutions.full_prompt(FICHE)


def test_au_plus_un_quart_de_la_duree():
    assert any("du temps" in e for e in _errs({"reconstitutions": {"feu": FICHE}}, _shots(t1=20)))


def test_pas_d_incendie_ajoute_a_une_archive():
    fumee = [{"type": "image", "image": "b", "keys": [[0, .5, .5, .9]], "t0": 50, "t1": 55, "fx": {"atmo": "fumee"}}]
    plan = {"reconstitutions": {"feu": FICHE}}
    assert any("[atmo]" in e for e in _errs(plan, _shots(extra=fumee)))
    fumee[0]["fx"]["atmo_source"] = "la gravure montre le palais en flammes"
    assert _errs(plan, _shots(extra=fumee)) == []
    lueur = [dict(fumee[0], fx={"atmo": "lueur"})]
    assert _errs(plan, _shots(extra=lueur)) == []
    inconnue = [dict(fumee[0], fx={"atmo": "neige"})]
    assert any("inconnue" in e for e in _errs(plan, _shots(extra=inconnue)))


def _jpeg():
    buf = io.BytesIO(); Image.new("RGB", (1024, 1024), (160, 90, 50)).save(buf, "JPEG")
    return base64.b64encode(buf.getvalue()).decode()


class _Resp:
    status_code = 200
    text = ""

    def json(self):
        return {"result": {"image": _jpeg()}, "success": True}


def test_generation_par_cloudflare(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc"); monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "tok")
    monkeypatch.setattr(reconstitutions.requests, "post", lambda url, **kw: calls.append((url, kw)) or _Resp())
    plan = {"reconstitutions": {"feu": FICHE}}
    reg = reconstitutions.generate(tmp_path, plan)
    assert (tmp_path / "img" / "feu.jpg").exists() and Image.open(tmp_path / "img" / "feu.jpg").width == reconstitutions.WIDTH
    assert set(calls[0][1]["json"]) == {"prompt", "steps"}   # une clé de plus : HTTP 400
    assert "flux-1-schnell" in calls[0][0] and calls[0][1]["json"]["steps"] == reconstitutions.STEPS
    assert reg["feu"]["sujet"] == FICHE["sujet"] and json.loads((tmp_path / "img" / "reconstitutions.json").read_text())
    reconstitutions.generate(tmp_path, plan)                 # déjà faite, même prompt : pas de nouvel appel
    assert len(calls) == 1
    reconstitutions.generate(tmp_path, {"reconstitutions": {"feu": dict(FICHE, seed=3)}})   # autre tirage
    assert len(calls) == 2


def test_sans_secrets_ou_quota_le_dit(tmp_path, monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False); monkeypatch.delenv("CF_ACCOUNT_ID", raising=False)
    with pytest.raises(reconstitutions.Indisponible, match="secrets"):
        reconstitutions.generate(tmp_path, {"reconstitutions": {"feu": FICHE}})
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc"); monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "tok")

    class Refus(_Resp):
        status_code = 403
        text = "forbidden"
    monkeypatch.setattr(reconstitutions.requests, "post", lambda url, **kw: Refus())
    with pytest.raises(reconstitutions.Indisponible, match="Workers AI"):
        reconstitutions.generate(tmp_path, {"reconstitutions": {"feu": FICHE}})


def test_rendu_etiquette_et_ambiances(tmp_path):
    from auracontent.channels.frontieres.frames import Renderer
    from auracontent.channels.frontieres.timeline import FPS
    ep = _episode(tmp_path, [
        {"from": 0, "to": "L1", "image": "a", "keys": [[0, .5, .5, 1]], "fx": {"atmo": "poussiere"}},
        {"from": "L1", "to": "fin", "type": "reconstitution", "image": "a", "keys": [[0, .5, .5, 1]],
         "fx": {"atmo": "braises"}}])
    tl = timeline.load(ep); r = Renderer(ep, tl)
    t = (r.shots[1]["t0"] + r.shots[1]["t1"]) / 2
    fr = r.frame(int(t * FPS))
    s = r.shots[1]
    plain = dict(s, type="image", fx={})
    r.shots[1] = plain
    fr_sans = r.frame(int(t * FPS))
    assert np.abs(fr.astype(int) - fr_sans.astype(int)).mean() > 1      # étiquette et braises visibles
    for kind in ("fumee", "lueur", "poussiere", "braises"):
        out = r.atmo(np.full((r.size[1], r.size[0], 3), 100, np.float32), {"fx": {"atmo": kind}}, 2.0)
        assert out.shape == (r.size[1], r.size[0], 3) and np.isfinite(out).all() and abs(out.mean() - 100) > 0.05
