"""Style « enquête » : plan vérifié avant la voix, chaque mise en page se dessine, le son suit l'image, l'ancien style ne bouge pas."""
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from auracontent.channels.mystery import cli, enquete, lint, score
from auracontent.channels.mystery.timeline import FPS, load

EP = Path("episodes/mystery/essais/joconde-empreinte")


def _plan():
    return json.loads((EP / "plan.json").read_text(encoding="utf-8"))


@pytest.fixture
def episode(tmp_path):
    def faire(plan):
        ep = tmp_path / "ep"
        (ep / "img").mkdir(parents=True, exist_ok=True); (ep / "voice").mkdir(exist_ok=True)
        for k in plan["images"]:
            Image.fromarray(np.random.default_rng(1).integers(0, 255, (400, 300, 3), np.uint8)).save(ep / "img" / f"{k}.jpg")
        t, L = 0.0, []
        for ln in plan["lines"]:
            d = .4 + len(ln["text"]) / 18; L.append({"t0": t, "t1": t + d, "text": ln["text"]}); t += d + .35
        (ep / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        (ep / "voice" / "timing.json").write_text(json.dumps({"duration": t, "lines": L}), encoding="utf-8")
        return ep
    return faire


def test_modele_respecte_les_regles():
    plan = _plan()
    assert enquete.verifier(plan) == [] and lint.text_errors(plan, []) == []


def test_chaque_plan_se_dessine_et_bouge(episode):
    ep = episode(_plan()); tl = load(ep); r = cli.dessinateur(ep, tl)
    assert isinstance(r, enquete.Enquete)
    for s in r.shots:
        a, b = (r.frame(int((s["t0"] + (min(s["t1"], tl.vo_end) - s["t0"]) * k) * FPS)) for k in (.12, .9))
        assert a.shape == (1920, 1080, 3) and b.max() > 180 and np.abs(a.astype(int) - b).mean() > .05, s["type"]
        assert b[1450:].max() < 30, f"{s['type']} : rien dans la zone couverte par les plateformes"


def test_autres_mises_en_page(episode):
    """Celles que le modèle n'utilise pas : heure, nombre, citation."""
    plan = _plan(); im = "uffizi"
    plan["shots"][5] = {"from": "L6-0.15", "to": "L7-0.15", "type": "heure", "image": im, "source": "photo", "de": ["lundi", "07:00"], "a": ["mardi", "≈ 24 h"]}
    plan["shots"][7] = {"from": "L8-0.15", "to": "L9-0.15", "type": "nombre", "valeur": 257, "mot": "employés", "oublie": "un seul oublié"}
    plan["shots"][9] = {"from": "L10-0.15", "to": "L11-0.15", "type": "citation", "image": "carry", "source": "journal", "surligne": [[.1, .4, .8, .5]],
                        "texte": "« La Joconde a disparu du Louvre »", "auteur": "un journal"}
    ep = episode(plan); r = cli.dessinateur(ep, load(ep))
    for i in (5, 7, 9):
        assert r.frame(int((r.shots[i]["t1"] - .1) * FPS)).max() > 180


def test_son_suit_l_image(episode):
    ep = episode(_plan()); tl = load(ep); r = cli.dessinateur(ep, tl); mus, sfx = enquete.musique(tl, r.shots, r.sons, score.SR)
    assert len(mus) == len(sfx) == int(score.SR * tl.dur) and np.isfinite(mus).all() and np.abs(sfx).max() > .1
    assert {n for n, _ in r.sons} >= {"photo", "crayon", "coup", "note1"}


@pytest.mark.parametrize("casse, mot", [
    (lambda p: p["shots"][0].update(type="titre", lignes=["x"]), "1er plan"),
    (lambda p: p["shots"][3].update(type="carte"), "inconnu"),
    (lambda p: p["shots"][3].pop("source"), "source"),
    (lambda p: p["shots"][5].update(source="photo de l'empreinte"), "schéma"),
    (lambda p: p["images"].pop("uffizi"), "absente"),
])
def test_plan_casse_refuse(casse, mot):
    plan = _plan(); casse(plan)
    assert any(mot in e for e in enquete.verifier(plan))


def test_jamais_deux_enquetes_de_suite():
    plan = _plan(); avant = {"style": "enquete", "lines": [], "shots": []}
    assert any("[style]" in e for e in lint.check(plan, [], [avant])[0])
    assert not any("[style]" in e for e in lint.check(plan, [], [avant, {"lines": [], "shots": []}])[0])


def test_style_habituel_inchange():
    from auracontent.channels.mystery.frames import Renderer
    assert not issubclass(Renderer, enquete.Enquete) and "style" not in json.loads(Path("episodes/mystery/_exemple/plan.json").read_text(encoding="utf-8"))


def test_sous_titres_equilibres():
    assert enquete.couper("On est chez nous ?", 50, 960)[-1].endswith("nous\u00a0?")
    assert len(enquete.couper("Il abandonne le cadre et la vitre dans un escalier.", 50, 960)) == 2
