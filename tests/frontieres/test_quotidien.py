"""Épisode de la semaine construit jour après jour : programme du cron, voix lue en plusieurs jours, durée méritée."""
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from auracontent.channels.frontieres import cli, lint, voice

ROOT = Path(__file__).resolve().parents[2]


def _programme_script() -> str:
    wf = yaml.safe_load((ROOT / ".github/workflows/generator_video.yml").read_text())
    step = next(s for s in wf["jobs"]["frontieres"]["steps"] if s.get("name") == "Dossier de l'épisode")
    return step["run"]


def _run(tmp_path, episodes, auto=True, redo=""):
    base = tmp_path / "episodes/frontieres/longs"; base.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date()
    for days_ago, name, files in episodes:
        d = base / f"{(today - timedelta(days=days_ago)).isoformat()}-{name}"; d.mkdir()
        for f in files:
            (d / f).write_text("{}")
    out = tmp_path / "out.txt"; out.write_text("")
    env = dict(os.environ, FORMAT="long", GEMINI_API_KEY="k", AUTO="true" if auto else "false", REDO=redo,
               GITHUB_OUTPUT=str(out), RUNNER_TEMP=str(tmp_path))
    subprocess.run(["bash", "-e", "-c", _programme_script()], cwd=tmp_path, env=env, check=True, capture_output=True)
    return dict(line.split("=", 1) for line in out.read_text().splitlines() if "=" in line), today


def test_reprend_l_episode_de_la_semaine(tmp_path):
    o, _ = _run(tmp_path, [(9, "ancien", ["plan.json"]), (2, "kongo", ["plan.json"])])
    assert o["action"] == "reprise" and o["episode"].endswith("-kongo")


def test_episode_deja_depose_rien_a_faire_sauf_lundi(tmp_path):
    o, today = _run(tmp_path, [(2, "kongo", ["plan.json", "publication.json"])])
    assert o["action"] == ("realisateur" if today.isoweekday() == 1 else "rien")


def test_episode_bloque_le_realisateur_reprend(tmp_path):
    o, _ = _run(tmp_path, [(1, "mali", ["plan.json", "PROBLEME.md"])])
    assert o["action"] == "realisateur" and o["episode"].endswith("-mali")


def test_semaine_sans_episode_recent_nouvel_episode(tmp_path):
    o, _ = _run(tmp_path, [(8, "vieux", ["plan.json", "publication.json"])])
    assert o["action"] == "realisateur" and o["episode"] == ""


def test_lancement_manuel_inchange(tmp_path):
    o, _ = _run(tmp_path, [(2, "kongo", ["plan.json"])], auto=False)
    assert o["action"] == "realisateur" and o["episode"] == ""


def test_voix_incomplete_n_est_pas_une_panne(tmp_path, monkeypatch):
    (tmp_path / "plan.json").write_text(json.dumps({"format": "long", "title": "T", "lines": [{"text": "Une phrase."}]}))
    (tmp_path / "voice").mkdir()

    def stop(ep):
        raise voice.VoixIncomplete(2, 6, "quota")
    monkeypatch.setattr(cli.voice, "build", stop)
    monkeypatch.setattr(cli.lint, "text_errors", lambda plan, hist, *date: [])
    assert cli.main([str(tmp_path), "voice"]) == cli.VOIX_INCOMPLETE
    assert json.loads((tmp_path / "voice/incomplet.json").read_text()) == {"blocs_lus": 2, "blocs": 6}


@pytest.mark.parametrize("words, archives, ok", [(1500, 54, True), (6000, 190, True), (6000, 80, False), (9000, 285, True), (9500, 300, False)])
def test_duree_meritee_par_la_matiere(words, archives, ok):
    lines = [{"text": " ".join(["mot"] * 99) + " fin."} for _ in range(words // 100)]
    shots = [{"type": "image", "image": f"a{i}", "keys": [[0, .5, .5, .6]], "t0": i, "t1": i + 1} for i in range(archives)]
    shots.insert(1, {"type": "map", "t0": 0.5, "t1": 0.9})
    errors, _ = lint.check({"format": "long", "title": "Un titre", "lines": lines}, shots)
    bad = [e for e in errors if e.startswith(("[densite]", "[longueur]"))]
    assert (not bad) == ok, bad



def test_reprise_manuelle_lit_l_entree_du_lancement():
    """13/12 : le programme du jour lisait sa propre sortie au lieu de frontieres_episode (reprise manuelle impossible)."""
    wf = yaml.safe_load((ROOT / ".github/workflows/generator_video.yml").read_text())
    steps = {s.get("name"): s for s in wf["jobs"]["frontieres"]["steps"]}
    assert steps["Dossier de l'épisode"]["env"]["REDO"] == "${{ inputs.frontieres_episode }}"
    assert steps["Retrouver l'épisode réalisé"]["env"]["REDO"] == "${{ steps.ep.outputs.episode }}"


def test_mode_shorts_seuls(tmp_path):
    base = tmp_path / "episodes/frontieres/longs"; d = base / "2026-12-12-behanzin"; d.mkdir(parents=True)
    (d / "plan.json").write_text("{}")
    out = tmp_path / "out.txt"; out.write_text("")
    env = dict(os.environ, FORMAT="long", GEMINI_API_KEY="k", AUTO="false", SHORTS_SEULS="true",
               REDO="episodes/frontieres/longs/2026-12-12-behanzin", GITHUB_OUTPUT=str(out), RUNNER_TEMP=str(tmp_path))
    subprocess.run(["bash", "-e", "-c", _programme_script()], cwd=tmp_path, env=env, check=True, capture_output=True)
    o = dict(line.split("=", 1) for line in out.read_text().splitlines() if "=" in line)
    assert o["action"] == "shorts" and o["episode"].endswith("2026-12-12-behanzin")


def test_rarete_demandee_pour_un_nouvel_episode_long():
    from auracontent.channels.frontieres import rarete
    lines = [{"text": " ".join(["mot"] * 99) + " fin."} for _ in range(15)]
    shots = [{"type": "image", "image": f"a{i}", "keys": [[0, .5, .5, .6]], "t0": i, "t1": i + 1} for i in range(60)]
    shots.insert(1, {"type": "map", "t0": 0.5, "t1": 0.9})
    plan = {"format": "long", "title": "Un titre", "lines": lines}
    assert any(e.startswith("[rarete]") for e in lint.check(plan, shots, [])[0])          # nouvel épisode : exigée
    assert not any(e.startswith("[rarete]") for e in lint.check(plan, shots, None)[0])    # ancien épisode : non
    plan["rarete"] = {"recherche": "x", "verdict": "rare", "angle": "y"}
    assert not any(e.startswith("[rarete]") for e in lint.check(plan, shots, [])[0])
    vids = [{"vues": 900_000}, {"vues": 120_000}, {"vues": 60_000}]
    assert rarete.verdict(vids) == "saturé" and rarete.verdict(vids[1:2]) == "traité" and rarete.verdict([{"vues": 4000}]) == "rare"
