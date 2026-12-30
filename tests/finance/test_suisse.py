"""Style suisse du Fric en Clair (30/12/2026) : règles des scènes, images, bruitages."""
import copy
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from auracontent.channels.finance import cli, plan, score, suisse, voice

ROOT = Path(__file__).resolve().parents[2]
MODELE = ROOT / "episodes" / "finance" / "essais" / "frais-bancaires-suisse"


@pytest.fixture
def modele():
    return json.loads((MODELE / "plan.json").read_text(encoding="utf-8"))


def _episode(tmp_path, p):
    (tmp_path / "plan.json").write_text(json.dumps(p), encoding="utf-8")
    voice.build(tmp_path, preview=True)
    return cli._timeline(tmp_path)


def test_modele_valide(modele, tmp_path):
    assert plan.check(modele) == []
    tl, r = _episode(tmp_path, modele)
    assert isinstance(r, suisse.Renderer) and plan.check_refs(modele, tl) == []


@pytest.mark.parametrize("fmt", ["vertical", "paysage"])
def test_images(modele, tmp_path, fmt):
    modele["scenes"].insert(-1, {"type": "citation", "from": "L14.end", "texte": "Une phrase exacte de la source citée ici.", "surligne": "phrase exacte",
                                 "source": "bdf", "source_nom": "Banque de France"})
    modele["format"] = fmt
    _tl, r = _episode(tmp_path, modele)
    assert {s["type"] for s in r.scenes} == set(suisse.TYPES)
    m = r.M["m"]
    for s in r.scenes:
        for t in (s["t0"] + .15, s["t0"] + .5, s["t1"] - .05):
            im = r.frame(int(t * 30) + 1)
            assert im.shape == (r.H, r.W, 3)
            assert im.std() > 12, (s["type"], t)                                         # jamais d'écran vide
            bord = im[r.M["art"][1]:r.M["art"][3], r.W - m + 6:]
            assert s["type"] == "tableau" or bord.std(axis=(0, 1)).max() < 2, (s["type"], t)              # rien ne sort de la marge
    rouge = lambda im: ((im[..., 0] > 200) & (im[..., 1] < 40)).sum()                    # noqa: E731
    assert rouge(r.frame(int((r.scenes[2]["t1"] - .1) * 30))) > 200_000                  # le montant sur rouge
    assert np.array_equal(r.frame(100), r.frame(100))


def test_phrase_garde_sa_typographie(modele, tmp_path):
    _tl, r = _episode(tmp_path, modele)
    mots = [m for _t, m in r._mots_dits(12)]
    assert "l'astuce\u00a0:" in mots and "«\u00a0commission" in mots and "960\u00a0€" in [m for _t, m in r._mots_dits(5)]


@pytest.mark.parametrize("i,change,attendu", [
    (3, {"total": "90"}, "ne fait pas 90"), (3, {"n": 1}, "2 à 120 carrés"), (0, {"valeurs": [1]}, "2 à 12 nombres"),
    (0, {"montre": ["43 €", "35 €", "27 €", "19 €", "11 €", "-12 €"]}, "affiche « -12 € »"), (2, {"valeur": "1234567"}, "6 signes"),
    (1, {"bonhomme": {"expr": "choc"}}, "ni bonhomme"), (6, {"rouge": 9}, "de 0 à 4"), (5, {"at": ["L7"]}, "autant de « at »"),
    (7, {"source": "zz"}, "absente de sources"), (4, {"type": "accroche"}, "inconnu en style suisse"), (10, {"next": ""}, "next")])
def test_refus(modele, i, change, attendu):
    p = copy.deepcopy(modele); p["scenes"][i].update(change)
    assert any(attendu in e for e in plan.check(p)), plan.check(p)


def test_deux_scenes_pareilles_et_sujet(modele):
    modele["scenes"][1] = {**modele["scenes"][5], "from": "L1"}; modele["scenes"][2] = {**modele["scenes"][5], "from": "L3"}; modele["sujet"] = ""
    errs = " ".join(plan.check(modele))
    assert "change de forme" in errs and "« sujet »" in errs


def test_obligatoire_a_partir_de_2027(tmp_path):
    for nom, refuse in (("2026-12-31-x", False), (suisse.SINCE + "-x", True)):
        ep = tmp_path / "finance" / nom; shutil.copytree(ROOT / "episodes" / "finance" / "_exemple", ep)
        if refuse:
            with pytest.raises(plan.PlanError, match="obligatoire"):
                cli.check(ep)
        else:
            try:
                cli.check(ep)
            except plan.PlanError as e:
                assert "obligatoire" not in str(e)


def test_son(modele, tmp_path):
    tl, r = _episode(tmp_path, modele)
    cues = cli.cues(r)
    assert cues[0][0] == 0 and all(0 <= t <= tl.dur and (score.SFX / n).exists() for t, n, _g in cues)
    m = score.music(6.0, "suisse")
    assert len(m) == 6 * score.SR and 0.4 < np.abs(m).max() <= 0.5
