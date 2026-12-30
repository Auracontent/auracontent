"""Images variées des épisodes longs et carte animée (29/12/2026)."""
import json

import cv2
import numpy as np
import pytest

from auracontent.channels.frontieres import carte, frames, lint, timeline
from auracontent.channels.frontieres import documentaire as D

DATE = "2027-01-04"


@pytest.fixture(autouse=True)
def _short_after():
    yield
    frames.configure("short")


FICHE = {"sujet": "Une lettre signée", "prompt": "a hand signing a letter with a fountain pen on a wooden desk, 1960", "seed": 2,
         "connu": "la lettre existe", "invente": "le bureau, la main", "sources": ["archives"], "style": "realiste"}


def _shots():
    im = lambda n: {"type": "image", "image": f"{n}{next(c)}", "nature": n, "keys": [[0, .5, .5, .9], [1, .5, .5, .7]]}   # noqa: E731
    c = iter(range(99))
    out = [im("objet"), im("photo"), im("photo"), {"type": "citation", "image": "p", "text": "Non.", "qui": "X", "source": "1960"},
           im("portrait"), {"type": "map", "pourquoi": "la sécession", "zones": [{"provinces": ["COD:Katanga"], "label": "Katanga"}]},
           im("photo"), {"type": "mots", "background": "p", "mots": [{"text": "Le président"}, {"text": "Le Parlement"}]},
           {"type": "reconstitution", "image": "r"}, {"type": "mots", "background": "p", "mots": [{"text": "91 %"}], "source": "INS, 1959"}]
    return [{**s, "t0": 8.0 * k, "t1": 8.0 * k + 8} for k, s in enumerate(out)]


def _plan(**kw):
    return {"format": "long", "title": "t", "lines": [{"text": "Il dit : « Non. »"}], "note_voix_archives": "rien",
            "recit": {"voix": [{"ligne": 0, "qui": "Baudouin", "camp": "Belgique", "source": "1960", "adversaire": True}]},
            "plaques": [{"text": "Léopoldville", "sub": "30 juin 1960"}] * 4,
            "reconstitutions": {"r": FICHE}, **kw}


def _regles(shots=None, date=DATE, **kw):
    return {e.split("]")[0][1:] for e in lint.check(_plan(**kw), shots or _shots(), None, date)[0]}


NOUVELLES = {"nature", "preuve", "variete", "plaque", "mots", "ecrits", "adversaire", "carte", "sobriete", "reconstitution"}


def test_plan_varie_accepte_et_anciens_inchanges():
    assert not _regles() & NOUVELLES
    assert "sobriete" in _regles(date="2026-12-28") and "nature" not in _regles(date="2026-12-28")     # Éthiopie : comme avant
    assert D.appliquer(_plan(), DATE)["varie"] and "plaques" not in D.appliquer(_plan(), "2026-12-28")


def test_refus():
    s = _shots(); s[0]["nature"] = "photo"
    assert "preuve" in _regles(s)
    s = _shots(); del s[1]["nature"]
    assert "nature" in _regles(s)
    s = [{**_shots()[1], "image": f"x{k}", "t0": 8. * k, "t1": 8. * k + 8} for k in range(5)]
    assert {"variete", "ecrits"} <= _regles(s) and "variete" not in _regles(s[:4])
    assert "plaque" in _regles(plaques=[])
    s = _shots(); del s[9]["source"]
    assert "mots" in _regles(s)
    s = _shots(); s[5]["zones"] = [{"provinces": ["COD:Shaba"]}]
    assert "carte" in _regles(s)
    s[5]["zones"] = [{"points": [[0, 0], [1, 0], [1, 1]]}]
    assert "carte" in _regles(s)                                            # tracé sans source
    s = _shots(); s[5]["type"] = "sign"
    assert "sobriete" in _regles(s)
    loin = [{"text": "mot " * 120}, {"text": "Il dit : « Non. »"}]
    r = _plan()["recit"]; r["voix"][0]["ligne"] = 1
    assert "adversaire" in _regles(lines=loin, recit=r)
    assert any(e.startswith("[adversaire]") for e in lint.text_errors(_plan(recit={}), None, DATE))     # vu avant la voix


def test_plaques_sans_chevauchement():
    class TL:
        paroles = [(20.0, 30.0, "x", "…")]
        t = staticmethod(float)
    def go(a, b, **kw):
        out = []
        D.controler_plaques({"plaques": [{"text": "X", "from": a, "to": b}], **kw}, _shots(), TL, lambda k, m: out.append(m))
        return out
    assert not go(1, 5) and go(1, 2) and go(21, 25) and go(41, 45)          # trop court ; vraie voix ; carte
    assert go(1, 5, labels=[{"text": "l", "from": 3, "to": 8}])


@pytest.mark.parametrize("size", [(960, 540), (540, 960)])
def test_carte_animee(size):
    c = carte.Carte({"t0": 0, "t1": 8, "zones": [{"provinces": ["COD:Katanga"], "label": "Katanga"}],
                     "pins": [{"lon": 15.3, "lat": -4.3, "label": "Léopoldville", "at": 3}],
                     "route": {"from": [15.3, -4.3], "to": [27.5, -11.7], "cross": True}}, float, size)
    rouge = lambda f: int(((f[..., 0] > 90) & (f[..., 0] > 2 * f[..., 1])).sum())       # noqa: E731
    a, b, z = (c.frame(t, frames.paste) for t in (0.2, 1.6, 7.9))
    assert a.shape == (size[1], size[0], 3) and rouge(a) == 0 < rouge(b) < rouge(z)       # le territoire s'étend, la caméra avance
    assert c.vue(1)[2] < 0.7 * c.vue(0)[2]
    assert not carte.problemes({"zones": [{"pays": ["ETH", "ZAF"]}]})


def test_rendu_des_nouveaux_plans(tmp_path):
    ep = tmp_path / f"{DATE}-essai"
    (ep / "img").mkdir(parents=True); (ep / "voice").mkdir()
    cv2.imwrite(str(ep / "img" / "p.jpg"), np.random.default_rng(1).integers(90, 170, (900, 1600, 3), np.uint8))
    sh = [{"type": "image", "image": "p", "keys": [[0, .5, .5, 1.]], "from": 0, "to": 4},
          {"type": "mots", "background": "p", "mots": [{"text": "91 %"}], "source": "INS", "from": 4, "to": 8},
          {"type": "map", "zones": [{"pays": ["COD"]}], "from": 8, "to": 14},
          {"type": "reconstitution", "image": "p", "keys": [[0, .5, .5, 1.]], "from": 14, "to": "fin"}]
    (ep / "plan.json").write_text(json.dumps({"format": "long", "lines": [{"text": "Une phrase."}], "shots": sh,
                                              "plaques": [{"text": "LÉOPOLDVILLE", "sub": "30 juin 1960", "from": 1, "to": 3.5}]}))
    (ep / "voice" / "timing.json").write_text(json.dumps({"lines": [{"t0": 0, "t1": 18, "text": "Une phrase."}], "duration": 18}))
    r = frames.Renderer(ep, timeline.load(ep))
    assert r.plan["carte"] == "animee"
    f = lambda t: r.frame(int(t * 30)).astype(int)                          # noqa: E731
    rouge = lambda a: (a[..., 0] - a[..., 1] > 60).sum()                    # noqa: E731
    assert rouge(f(2)[850:, :400]) > 200 and rouge(f(3.8)[850:, :400]) == 0             # filet rouge de la plaque
    assert f(7)[400:700, 700:1200].max() > 225 and f(7)[100:300].mean() < 90   # chiffre net sur archive assombrie
    assert rouge(f(12)) > 5000                                              # la carte garde son rouge


@pytest.mark.parametrize("change", [
    {"prompt": "vintage photo of a desk"}, {"prompt": "portrait of a minister"}, {"prompt": "a crowd in the street"},
    {"personnage": "Lumumba"}, {"style": "photo"}, {"seed": None}])
def test_realiste_jamais_une_fausse_archive(change):
    f = {k: v for k, v in {**FICHE, **change}.items() if v is not None}
    assert "reconstitution" in _regles(reconstitutions={"r": f})


def test_realiste_reserve_aux_nouveaux_longs_et_hors_miniature():
    assert "reconstitution" in _regles(date="2026-12-28") and "reconstitution" in _regles(format="short")
    assert "reconstitution" in _regles(date="2026-12-30", miniature_image="r")      # permise depuis le 31/12/2026 (test_miniatures.py)
    s = _shots(); s[8]["fx"] = {"atmo": "poussiere"}
    assert "sobriete" not in _regles(s)
    s[1]["fx"] = {"atmo": "poussiere"}
    assert "sobriete" in _regles(s)                                         # jamais sur une archive


def test_trois_tirages_puis_celui_choisi(tmp_path, monkeypatch):
    from auracontent.channels.frontieres import reconstitutions as R
    from tests.frontieres.test_reconstitutions import _Resp
    calls = []
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc"); monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "tok")
    monkeypatch.setattr(R.requests, "post", lambda url, **kw: calls.append((url, kw)) or _Resp())
    ep = tmp_path / f"{DATE}-essai"; ep.mkdir()
    f = {k: v for k, v in FICHE.items() if k != "seed"}
    plan = {"format": "long", "reconstitutions": {"r": f}}
    reg = R.generate(ep, plan)
    assert len(calls) == R.TIRAGES and "flux-2-klein-4b" in calls[0][0] and calls[0][1]["files"]["width"] == (None, "1920")
    assert (ep / "build" / "reconstitutions.jpg").exists() and "re-enactment" in reg["r"]["prompt"]
    reg = R.generate(ep, {**plan, "reconstitutions": {"r": {**f, "seed": reg["r"]["seed"] + 1}}})
    assert len(calls) == R.TIRAGES and (ep / "img" / "r.jpg").exists()       # le tirage choisi est déjà là


def test_realiste_en_couleur_et_etiquete(tmp_path):
    ep = tmp_path / f"{DATE}-essai"
    (ep / "img").mkdir(parents=True); (ep / "voice").mkdir()
    a = np.zeros((900, 1600, 3), np.uint8); a[:] = (40, 90, 170)
    for k in ("r", "p"):
        cv2.imwrite(str(ep / "img" / f"{k}.jpg"), a)
    keys = [[0, .5, .5, 1.]]
    (ep / "plan.json").write_text(json.dumps({"format": "long", "lines": [{"text": "Une phrase."}], "reconstitutions": {"r": FICHE}, "shots": [
        {"type": "image", "image": "p", "keys": keys, "from": 0, "to": 5},
        {"type": "reconstitution", "image": "r", "keys": keys, "from": 5, "to": "fin"}]}))
    (ep / "voice" / "timing.json").write_text(json.dumps({"lines": [{"t0": 0, "t1": 10, "text": "Une phrase."}], "duration": 10}))
    r = frames.Renderer(ep, timeline.load(ep))
    ecart = lambda f: np.ptp(f[400:600, 800:1100].astype(int).mean((0, 1)))    # noqa: E731
    assert ecart(r.frame(60)) < 2 and ecart(r.frame(240)) > 40               # archive grise, reconstitution en couleur
    assert r._recon_badge(True).shape[1] > r._recon_badge(False).shape[1] and r.depth_strength(r.shots[1]) == 0.25
    assert r.depth_strength(r.shots[0]) == 0
    b = r._recon_badge(True); assert b.shape[0] < 45 and b.shape[1] < 420
    f = r.frame(240)[1080 - 26 - b.shape[0]:1080 - 26, 90:90 + b.shape[1]]
    assert f.max() > 190 and f.min() < 60                                    # lisible, en bas à gauche


def test_realiste_vide_si_personne_n_est_demande():
    from auracontent.channels.frontieres import reconstitutions as R
    assert R.AVEC in R.full_prompt(FICHE) and R.SANS not in R.full_prompt(FICHE)
    assert R.SANS in R.full_prompt({**FICHE, "prompt": "a radio set on a table"})
