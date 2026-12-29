"""Série « 101 départements » : accroche courte, retournement tardif, promesse tenue (29/12/2026)."""
import copy
import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

from auracontent.channels.mystery import cli, lint

TEXTES = ["Ce wagon a humilié deux pays.", "11 novembre 1918. À l'intérieur, l'Allemagne vaincue signe l'armistice.",
          "22 ans plus tard, Hitler gagne. Et il exige le même wagon.", "Il le fait sortir du musée et remettre au même endroit.",
          "Cette fois, c'est la France qui signe.", "Aujourd'hui, tu peux visiter ce wagon, dans la forêt de Compiègne.",
          "Ce n'est pas le vrai.", "Le vrai a brûlé en Allemagne, en 1945.",
          "Prochain épisode, à Paris : l'homme qui a vendu la tour Eiffel."]
REGLES = {"serie", "accroche", "retournement", "promesse", "aujourdhui", "prochain", "boucle", "tic", "date"}


def _plan(**kw):
    return {"slug": "wagon-compiegne", "header": "OISE · 60", "departement": {"code": "60", "nom": "Oise"}, "retournement": 6,
            "suivant": {"code": "75", "accroche": "l'homme qui a vendu la tour Eiffel"},
            "lines": [{"text": t} for t in TEXTES], **copy.deepcopy(kw)}


def _shots(aujourdhui=True):
    return [{"image": "a", "t0": 0, "t1": 3}, {"image": "b", "t0": 3, "t1": 6, "aujourdhui": aujourdhui}]


def _regles(plan, history=(), shots=None, date="2026-12-29"):
    errs, _ = lint.check(plan, _shots() if shots is None else shots, list(history), date)
    return {e.split("]")[0][1:] for e in errs} & REGLES


def test_texte_valide_par_le_createur():
    assert not _regles(_plan())


def test_anciens_episodes_inchanges():
    p = {"slug": "calendrier-republicain-fin", "lines": [{"text": "Un."}]}      # le slug n'a pas de date : c'est le dossier qui compte
    assert _regles(p, date="2026-12-28") == {"boucle"} and "serie" in _regles(p)
    assert _regles(p, date="essai-x") == {"boucle"}                                   # l'ancienne règle vaut toujours pour eux


@pytest.mark.parametrize("change,regle", [
    ({"departement": None}, "serie"), ({"departement": {"code": "20", "nom": "Corse"}}, "serie"), ({"header": "1918"}, "serie"),
    ({"retournement": 1}, "retournement"), ({"retournement": None}, "retournement"), ({"suivant": None}, "promesse"),
    ({"suivant": {"code": "75", "accroche": "autre chose"}}, "promesse"),
    ({"lines": [{"text": "Ce wagon a humilié la France puis l'Allemagne en 1918."}] + [{"text": t} for t in TEXTES[1:]]}, "accroche")])
def test_refus(change, regle):
    assert regle in _regles(_plan(**change))


def test_lieu_aujourdhui():
    assert _regles(_plan(), shots=_shots(False)) == {"aujourdhui"}


def test_promesse_tenue_et_jamais_deux_fois():
    assert _regles(_plan(), [{"departement": {"code": "02", "nom": "Aisne"}, "suivant": {"code": "60"}, "lines": []}]) == set()
    assert _regles(_plan(), [{"departement": {"code": "02", "nom": "Aisne"}, "suivant": {"code": "13"}, "lines": []}]) == {"promesse"}
    assert _regles(_plan(), [{"departement": {"code": "60", "nom": "Oise"}, "lines": []}]) == {"serie"}


def test_101_departements():
    assert len(lint.DEPARTEMENTS) == 101


def test_essai_arrete_ne_compte_pas(tmp_path):
    a = tmp_path / "2026-12-29-a"; b = tmp_path / "2026-12-30-b"
    a.mkdir(); b.mkdir()
    (a / "plan.json").write_text(json.dumps(_plan()))
    assert len(cli._history(b)) == 1
    (a / "PROBLEME.md").write_text("arrêté")
    assert cli._history(b) == []


def _etape(tmp_path, echoue="", probleme=False):
    """Joue l'étape « Retrouver l'épisode réalisé » du workflow avec de faux git et uv."""
    wf = yaml.safe_load((Path(__file__).parents[2] / ".github/workflows/generator_video.yml").read_text(encoding="utf-8"))
    run = next(s for s in wf["jobs"]["mystery"]["steps"] if s.get("id") == "done")["run"]
    run = run.replace("${{ steps.ep.outputs.date }}", "2026-12-29")
    assert "${{" not in run
    ep = tmp_path / "episodes/mystery/2026-12-29-wagon"; ep.mkdir(parents=True)
    (ep / "plan.json").write_text(json.dumps(_plan()))
    if probleme:
        (ep / "PROBLEME.md").write_text("faits invérifiables")
    (tmp_path / "episodes/mystery/departements.md").write_text("- [ ] 60 Oise : le wagon\n- [ ] 75 Paris\n")
    b = tmp_path / "bin"; b.mkdir()
    (b / "git").write_text('#!/bin/bash\necho "git $*" >> "$JOURNAL"\n[ "$1" = diff ] && exit 1\nexit 0\n')
    (b / "uv").write_text('#!/bin/bash\nE="${@: -2:1}"; S="${@: -1}"; echo "etape $S" >> "$JOURNAL"\n'
                          f'if [ "$S" = "{echoue}" ]; then echo "[accroche] refusée"; exit 1; fi\nmkdir -p "$E/voice"\n'
                          'if [ "$S" = voice ]; then touch "$E/voice/voice.wav" "$E/voice/timing.json"; fi\n'
                          'if [ "$S" = stills ]; then touch "$E/stills.jpg"; fi\nexit 0\n')
    for f in b.iterdir():
        f.chmod(0o755)
    (tmp_path / "episodes_avant.txt").write_text("")
    env = {**os.environ, "PATH": f"{b}:{os.environ['PATH']}", "RUNNER_TEMP": str(tmp_path), "REDO": "",
           "GITHUB_OUTPUT": str(tmp_path / "out"), "JOURNAL": str(tmp_path / "j")}
    p = subprocess.run(["bash", "-e", "-c", run], cwd=tmp_path, env=env, capture_output=True, text=True)
    return p, ep, (tmp_path / "j").read_text(), tmp_path


def test_planche_absente_terminee_automatiquement(tmp_path):
    p, ep, j, root = _etape(tmp_path)
    assert p.returncode == 0, p.stdout + p.stderr
    assert [x for x in j.splitlines() if x.startswith("etape")] == ["etape fetch", "etape voice", "etape stills"]
    assert "git push" in j and "dir=episodes/mystery/2026-12-29-wagon" in (root / "out").read_text()
    assert "- [x] 60 Oise : le wagon → 2026-12-29-wagon" in (root / "episodes/mystery/departements.md").read_text()


def test_erreur_affichee_et_travail_sauve(tmp_path):
    p, ep, j, root = _etape(tmp_path, echoue="voice")
    assert p.returncode == 1 and "[accroche] refusée" in p.stdout and "[accroche] refusée" in (ep / "PROBLEME.md").read_text()
    assert "git push" in j and "etape stills" not in j
    assert "- [ ] 60" in (root / "episodes/mystery/departements.md").read_text()


def test_probleme_du_realisateur_respecte(tmp_path):
    p, ep, j, _ = _etape(tmp_path, probleme=True)
    assert p.returncode == 1 and "etape" not in j and "git push" in j and "invérifiables" in p.stdout


def test_la_fin_montre_le_prochain():
    p = _plan(); fin = [*_shots(), {"image": "eiffel", "t0": 6, "t1": 9, "prochain": True}]
    assert _regles(p, date="2026-12-30") == {"promesse", "prochain"}
    p["suivant"]["nom"] = "Paris"
    assert not _regles(p, shots=fin, date="2026-12-30")
    assert _regles(p, shots=[*_shots(), {**fin[-1], "image": "a"}], date="2026-12-30") == {"prochain"}
    p["suivant"]["nom"] = "Lyon"
    assert _regles(p, shots=fin, date="2026-12-30") == {"promesse"}


@pytest.mark.parametrize("nom,accroche", [
    ("Paris", "l'homme qui a vendu la tour Eiffel"), ("Alpes-de-Haute-Provence", "le roi"),
    ("Seine-Maritime", "la sainte dont les reliques conservées depuis des siècles étaient complètement fausses")])
def test_carton_dans_le_cadre(nom, accroche):
    from auracontent.channels.mystery.frames import Renderer
    a = Renderer._endcard_suivant(None, nom, accroche)[..., 3]
    assert a.any() and not a[:, :30].any() and not a[:, -30:].any() and not a[-4:].any()
