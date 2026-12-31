"""Mamie Odette : le plan se vérifie, le minutage suit les voix, la prise Gemini se découpe, la tâche ne publie rien."""
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from auracontent.channels.odette import cli, son, temps, voice, voix_base
from tests.test_workflow import _ctx, _gh_eval

EP = Path("episodes/odette/la-chaussette")


def _plan():
    return json.loads((EP / "plan.json").read_text(encoding="utf-8"))


def test_episodes_verifies():
    for p in Path("episodes/odette").glob("*/plan.json"):
        assert cli.verifier(p.parent) == []


def test_minutage_suit_les_voix():
    plan = _plan()
    court = temps.calculer(plan, {ln["id"]: 1.0 for ln in plan["lignes"]})
    long = temps.calculer(plan, {ln["id"]: 1.5 for ln in plan["lignes"]})
    assert long["duree"] > court["duree"] + 4
    for r in (court, long):
        assert all(a["t1"] == b["t0"] for a, b in zip(r["plans"], r["plans"][1:]))          # ni trou ni chevauchement
        assert all(a["t1"] <= b["t0"] for a, b in zip(r["lignes"], r["lignes"][1:]))        # personne ne se coupe la parole
        assert r["lignes"][-1]["t1"] < r["duree"]


@pytest.mark.parametrize("casse, mot", [
    (lambda p: p["lignes"].pop(0), "absente"),
    (lambda p: p["lignes"][0].update(qui="ZOE"), "inconnu"),
    (lambda p: p["plans"][0].pop("lignes"), "dite 0 fois"),
])
def test_plan_casse_est_refuse(casse, mot):
    plan = _plan(); casse(plan)
    assert any(mot in e for e in temps.verifier(plan))


def test_replique_trop_longue_et_textes_de_publication():
    plan = _plan(); plan["lignes"][0]["texte"] = "mot " * 20; plan["publication"].pop("titre")
    err = " ".join(temps.verifier(plan))
    assert "trop longue" in err and "titre" in err


def test_minutage_d_essai_ne_se_publie_pas(tmp_path):
    from auracontent.channels.odette import rendu

    t = temps.estimer(_plan())
    assert t["essai"] and 30 < t["duree"] < 55 and all(ln["levres"] for ln in t["lignes"])
    (tmp_path / "voice").mkdir(); (tmp_path / "voice" / "temps.json").write_text(json.dumps(t), encoding="utf-8")
    with pytest.raises(SystemExit):
        rendu.video(tmp_path, tmp_path / "mix.wav")


@pytest.mark.parametrize("nom", sorted(son.MUSIQUES))
def test_chaque_musique_joue(nom):
    p = son.Piste(3); son.MUSIQUES[nom](p, .1, 2.8)
    assert np.isfinite(p.x).all() and np.abs(p.x).max() < 3 and (nom == "silence" or np.abs(p.x).max() > .01)


@pytest.mark.parametrize("nom", sorted(son.SONS))
def test_chaque_bruitage_joue(nom):
    p = son.Piste(3); son.SONS[nom](p, .5, 2.0)
    assert np.isfinite(p.x).all() and np.abs(p.x).max() > .005


def test_le_realisateur_ne_depense_pas_de_voix_et_ne_pousse_que_son_episode():
    job = yaml.safe_load(Path(".github/workflows/generator_video.yml").read_text(encoding="utf-8"))["jobs"]["odette"]
    st = {s.get("name"): s for s in job["steps"]}
    assert job["env"]["GEMINI_API_KEY"] == "${{ secrets.GEMINI_API_KEY_ODETTE }}"      # jamais la clé commune
    assert st["Claude réalise l'épisode"]["env"]["GEMINI_API_KEY"] == ""
    assert 'git add "$E" episodes/odette/idees.md' in st["Retrouver et garder l'épisode"]["run"]


def test_musique_inconnue_refusee():
    plan = _plan(); plan["plans"][0]["musique"] = "polka"
    assert son.verifier(plan)


def test_une_requete_par_personnage():
    g = voice.groupes(_plan())
    assert set(g) == {"ODETTE", "BASILE", "AGRAFE"}
    assert "e2" in [ln["id"] for ln in g["ODETTE"]]                # l'autre Odette parle avec la même voix


def _fausse_prise(durees, h):
    x = [np.zeros(int(.3 * voix_base.SR))]
    for d in durees:
        n = int(d * voix_base.SR); t = np.arange(n) / voix_base.SR
        x += [.3 * np.sin(2 * np.pi * 180 * t) * (.6 + .4 * np.sin(2 * np.pi * 4 * t)), np.zeros(int(h.uniform(1.1, 1.7) * voix_base.SR))]
    return np.concatenate(x)


def test_prise_decoupee_et_gardee(tmp_path, monkeypatch):
    """Une fausse prise Gemini par personnage (répliques très courtes comprises) ; relancer ne redemande rien."""
    from auracontent.services.audios import audio

    monkeypatch.setenv("GEMINI_API_KEY", "essai")
    plan = _plan(); appels = []; h = np.random.default_rng(1)
    ep = tmp_path / "ep"; ep.mkdir(); (ep / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    groupes = list(voice.groupes(plan).values())

    def faux(self, prompt, speech, path, script=None):
        g = groupes[len(appels)]; appels.append(prompt)
        assert self.gemini_models == voix_base.MODELES and len(set(voix_base.MODELES)) == 4          # quatre quotas, pas deux
        assert "silence" not in script["text"] and "silence" in script["style"]                     # 3.8 lit `text` mot pour mot
        voix_base._write(Path(path), _fausse_prise([max(.6, len(ln["texte"]) / 15) for ln in g], h))

    monkeypatch.setattr(audio.AudioEngine, "_gemini_request", faux)
    r = voice.build(ep)
    assert len(appels) == 3 and len(r["lignes"]) == len(plan["lignes"])
    for ln in r["lignes"]:
        assert ln["t1"] - ln["t0"] == pytest.approx(max(.6, len(ln["texte"]) / 15), abs=.25)
    voice.build(ep)
    assert len(appels) == 3
    assert son.mixer(ep).stat().st_size > 1_000_000


def _job():
    return yaml.safe_load(Path(".github/workflows/generator_video.yml").read_text(encoding="utf-8"))["jobs"]


def test_tache_chaque_jour_et_a_la_main():
    jobs = _job(); job = jobs["odette"]
    for ctx in (_ctx("workflow_dispatch"), _ctx("repository_dispatch"), _ctx("workflow_dispatch", "odette")):
        assert _gh_eval(job["if"], ctx)
    assert not _gh_eval(job["if"], _ctx("workflow_dispatch", "finance"))
    for autre in ("mystery", "finance", "frontieres"):
        assert not _gh_eval(jobs[autre]["if"], _ctx("workflow_dispatch", "odette"))
    depot = next(s for s in job["steps"] if s.get("name") == "Déposer pour le Publisher")
    assert _gh_eval(depot["if"], _ctx("workflow_dispatch")) and _gh_eval(depot["if"], _ctx("repository_dispatch"))
    assert yaml.safe_dump(job, allow_unicode=True).count("HF_TOKEN") == 2                    # le jeton ne va qu'à l'étape du dépôt


def _bash(etape, tmp_path, **env):
    import os
    import subprocess
    out = tmp_path / "sortie"; out.write_text("")
    script = next(s for s in _job()["odette"]["steps"] if s.get("name") == etape)["run"]
    subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, check=True, env=os.environ | {"GITHUB_OUTPUT": str(out)} | env)
    return out.read_text().strip()


def test_episode_bloque_repris_trois_fois_au_plus(tmp_path):
    a = tmp_path / "episodes/odette/le-test"; a.mkdir(parents=True)
    nom = "Épisode à refaire ou à reprendre"
    assert _bash(nom, tmp_path, DEMANDE="", IMPOSE="") == "dir="                              # rien en attente : nouvel épisode
    (a / "A_REPRENDRE").write_text("jour 1\n")
    assert _bash(nom, tmp_path, DEMANDE="", IMPOSE="") == "dir=episodes/odette/le-test"
    assert _bash(nom, tmp_path, DEMANDE="", IMPOSE="Les clés") == "dir="                      # un sujet imposé passe devant
    assert _bash(nom, tmp_path, DEMANDE="episodes/odette/autre/", IMPOSE="") == "dir=episodes/odette/autre"
    (a / "A_REPRENDRE").write_text("jour 1\njour 2\njour 3\n")
    assert _bash(nom, tmp_path, DEMANDE="", IMPOSE="") == "dir="


def test_reprise_notee_puis_effacee(tmp_path):
    import subprocess
    g = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout  # noqa: E731
    a = tmp_path / "episodes/odette/le-test"; a.mkdir(parents=True); (a / "plan.json").write_text("{}")
    g("init", "-q"); g("add", "."); g("-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", "x")
    E = "episodes/odette/le-test"
    _bash("Noter la reprise", tmp_path, E=E, RESULTAT="failure", GITHUB_RUN_ID="1")
    assert "A_REPRENDRE" in g("ls-files") and "à reprendre" in g("log", "-1", "--format=%s")
    _bash("Noter la reprise", tmp_path, E=E, RESULTAT="success", GITHUB_RUN_ID="2")
    assert "A_REPRENDRE" not in g("ls-files")


def test_publication_config_et_secrets():
    from auracontent.channels.config import load_channel_config
    cfg = load_channel_config("odette")["publish"]
    pub = Path(".github/workflows/publisher.yml").read_text(encoding="utf-8")
    for nom in [cfg["zernio_key_env"]] + [p["account_env"] for p in cfg["platforms"]]:
        assert nom.endswith("_ODETTE") and f"{nom}: ${{{{ secrets.{nom} }}}}" in pub
    assert cfg["ordre"] == "file" and cfg["youtube"]["madeForKids"] is False
    dossiers = [load_channel_config(c)["publish"]["hf_folder"] for c in ("mystery", "finance", "finance_longs", "frontieres", "frontieres_shorts")]
    assert cfg["hf_folder"] not in dossiers


def test_depot_une_seule_fois(tmp_path, monkeypatch):
    from auracontent.services.publishing import hf_storage
    envois = []
    monkeypatch.setattr(hf_storage, "upload_video", lambda *a, **k: envois.append((a, k)) or "odette/x.mp4")
    ep = tmp_path / "le-test"; (ep / "out").mkdir(parents=True); (ep / "out" / "le-test.mp4").write_bytes(b"x")
    plan = _plan(); (ep / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    assert plan["publication"]["deja_en_ligne"] and cli.upload(ep) is None and envois == []      # déjà publié à la main
    plan["publication"].pop("deja_en_ligne"); (ep / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    assert cli.upload(ep) == "odette/x.mp4"
    (a, k), = envois
    assert a[3] == "odette" and "#mamieodette" in a[4] and k["title"] == plan["publication"]["titre"] and k["comment"]
