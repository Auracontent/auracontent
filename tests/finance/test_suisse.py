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
    modele["scenes"].insert(-1, {"type": "face", "from": "L14.end+0.15", "gauche": {"valeur": "4 €", "nom": "a"}, "droite": {"valeur": "20 €", "nom": "b"}, "rouge": 1})
    modele["format"] = fmt
    _tl, r = _episode(tmp_path, modele)
    assert {s["type"] for s in r.scenes} == set(suisse.TYPES)
    m = r.M["m"]
    for s in r.scenes:
        for t in (s["t0"] + .15, min(s["t0"] + .5, s["t1"] - .05), s["t1"] - .05):
            im = r.frame(int(t * 30) + 1)
            assert im.shape == (r.H, r.W, 3)
            assert im.std() > 12, (s["type"], t)                                         # jamais d'écran vide
            bord = im[r.M["art"][1]:r.M["art"][3], r.W - m + 6:]
            assert s["type"] == "tableau" or bord.std(axis=(0, 1)).max() < 2, (s["type"], t)              # rien ne sort de la marge
    rouge = lambda im: ((im[..., 0] > 200) & (im[..., 1] < 40)).sum()                    # noqa: E731
    assert rouge(r.frame(int((r.scenes[3]["t1"] - .1) * 30))) > 200_000                  # le montant sur rouge
    assert np.array_equal(r.frame(100), r.frame(100))


def test_phrase_garde_sa_typographie(modele, tmp_path):
    _tl, r = _episode(tmp_path, modele)
    mots = [m for _t, m in r._mots_dits(12)]
    assert "l'astuce\u00a0:" in mots and "«\u00a0commission" in mots and "960\u00a0€" in [m for _t, m in r._mots_dits(5)]


@pytest.mark.parametrize("i,change,attendu", [
    (4, {"total": "90"}, "ne fait pas 90"), (4, {"n": 1}, "2 à 120 carrés"), (0, {"valeurs": [1]}, "2 à 12 nombres"),
    (0, {"montre": ["43 €", "35 €", "27 €", "19 €", "11 €", "-12 €"]}, "affiche « -12 € »"), (3, {"valeur": "1234567"}, "6 signes"),
    (1, {"bonhomme": {"expr": "choc"}}, "ni bonhomme"), (7, {"rouge": 9}, "de 0 à 4"), (6, {"at": ["L7"]}, "autant de « at »"),
    (8, {"source": "zz"}, "absente de sources"), (5, {"type": "accroche"}, "inconnu en style suisse"), (11, {"next": ""}, "next"),
    (8, {"surligne": "5 euros"}, "morceau exact"), (8, {"reference": ""}, "reference"), (2, {"objets": [{"objet": "fusee"}]}, "1 à 3 parmi"),
    (2, {"objets": [{"objet": "ticket", "lignes": [["a", "8 €"], ["b", "8 €"]], "total": "17 €"}], "at": ["L2"]}, "les lignes font 16.00")])
def test_refus(modele, i, change, attendu):
    p = copy.deepcopy(modele); p["scenes"][i].update(change)
    assert any(attendu in e for e in plan.check(p)), plan.check(p)


def test_deux_scenes_pareilles_et_sujet(modele):
    modele["scenes"][1] = {**modele["scenes"][6], "from": "L1"}; modele["scenes"][2] = {**modele["scenes"][6], "from": "L3"}; modele["sujet"] = ""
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


LONGUE = ROOT / "episodes" / "finance" / "essais" / "decouvert-ouverture-longue"


def test_ouverture_longue_modele(tmp_path):
    p = json.loads((LONGUE / "plan.json").read_text(encoding="utf-8"))
    assert plan.check(p) == []
    tl, r = _episode(tmp_path, p)
    assert plan.check_refs(p, tl) == [] and (r.W, r.H) == (1920, 1080)
    assert all(r.frame(int((s["t1"] - .05) * 30)).std() > 12 for s in r.scenes)
    assert "La commission d'intervention" in cli.chapitres(tmp_path)
    with pytest.raises(RuntimeError, match="jamais publié"):
        cli.upload(tmp_path)


def test_regles_du_format_long():
    p = json.loads((LONGUE / "plan.json").read_text(encoding="utf-8")); del p["extrait"]
    errs = " ".join(plan.check(p))
    assert "850 à 1700" in errs and "au moins 3 scènes « preuve »" in errs and "carte de fin" in errs
    for ln in p["lines"]:
        ln["text"] = ln["text"].replace("?", "."); ln.pop("repere", None)
    errs = " ".join(plan.check(p))
    assert "LA question" in errs and "chapitre YouTube" in errs


def test_abonnement_permis_abonne_toi_refuse(modele):
    modele["scenes"][1]["mots"] = ["ton", "abonnement"]
    assert not any("abonne-toi" in e for e in plan.check(modele))
    modele["scenes"][1]["mots"] = ["abonne-toi"]; del modele["scenes"][1]["at"]
    assert any("abonne-toi" in e for e in plan.check(modele))


def test_dessins():
    from auracontent.channels.finance.dessins import OBJETS, dessin
    for nom in OBJETS:
        im = np.asarray(dessin(nom, 300, montant="-200 €", titre="solde", lignes=[["a", "8 €"]], total="8 €"))
        assert im.shape == (300, 300, 4) and (im[..., 3] > 0).mean() > .15, nom


def test_voix_longue_en_plusieurs_prises(tmp_path, monkeypatch):
    from auracontent.channels.finance import voix_base as V
    lines = [{"text": "un deux trois quatre cinq six sept huit neuf dix"} for _ in range(60)]; lines[30]["repere"] = "Partie 2"
    b = V.blocs(lines)
    assert [i for r in b for i in r] == list(range(60)) and all(len(r) <= V.BLOC_PHRASES for r in b) and len(b) > 1
    assert len(V.blocs(lines[:12])) == 1
    appels = []

    def faux(p, d, n):
        appels.append(len(p["lines"]))
        if len(appels) == 2:
            raise RuntimeError("quota")
        return [np.full(V.SR // 2, 0.1 + .02 * len(appels), np.float32) for _ in p["lines"]]
    monkeypatch.setattr(V, "_generate_block", faux)
    with pytest.raises(RuntimeError):
        V.generate_lines({"lines": lines}, tmp_path)
    out = V.generate_lines({"lines": lines}, tmp_path)
    assert len(out) == 60 and appels.count(len(b[0])) >= 1 and len(appels) == len(b) + 1       # la 1re prise n'est pas relue
    assert abs(float(np.abs(out[-1]).max()) - float(np.abs(out[0]).max())) < .01                # même niveau d'une prise à l'autre


def test_file_des_longues():
    from auracontent.channels.config import load_channel_config
    a, b = (load_channel_config(c)["publish"] for c in ("finance", "finance_longs"))
    assert a["hf_folder"] != b["hf_folder"] and b["ordre"] == "file" and [p["platform"] for p in b["platforms"]] == ["youtube"]
    w = (ROOT / ".github/workflows/generator_video.yml").read_text(encoding="utf-8")
    assert "C=finance_longs" in w and "finance_longs" in (ROOT / ".github/workflows/publisher.yml").read_text(encoding="utf-8")
