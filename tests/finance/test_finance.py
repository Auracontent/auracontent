"""Format « expliqué par un bonhomme » (auracontent/channels/finance) : contrôle du plan, repères, images, bruitages."""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from auracontent.channels.finance import voice
from auracontent.channels.finance.timeline import load
from auracontent.channels.finance import cli, plan
from auracontent.channels.finance.frames import Renderer, stills_times

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "episodes" / "finance" / "_exemple"


def _plan() -> dict:
    return json.loads((EXAMPLE / "plan.json").read_text(encoding="utf-8"))


@pytest.fixture
def episode(tmp_path: Path) -> Path:
    ep = tmp_path / "2026-11-26-decouvert"
    ep.mkdir()
    shutil.copy(EXAMPLE / "plan.json", ep / "plan.json")
    voice.build(ep, preview=True)
    return ep


def _renderer(ep: Path, fmt: str | None = None) -> Renderer:
    tl = load(ep)
    if fmt:
        tl.plan["format"] = fmt
    tl.plan.setdefault("end_card_seconds", cli.END_CARD)
    return Renderer(ep, tl)


def test_exemple_valide():
    assert plan.check(_plan()) == []


def test_chiffre_sans_source_ni_exemple_refuse():
    p = _plan()
    p["lines"][1].pop("exemple")
    assert any("phrase 1 : chiffre sans" in e for e in plan.check(p))


def test_chiffre_sans_say_refuse():
    p = _plan()
    p["lines"][6].pop("say")
    assert any("phrase 6 : chiffre sans « say »" in e for e in plan.check(p))


def test_ordre_d_investir_refuse():
    p = _plan()
    p["lines"][15]["text"] = "Investis tout en bourse."
    assert any("ordre d'investir" in e for e in plan.check(p))


def test_abonne_toi_refuse():
    p = _plan()
    p["scenes"][-1]["next"] = "Abonne-toi, une vidéo par jour"
    assert any("abonne" in e for e in plan.check(p))


def test_premiere_et_derniere_scene():
    p = _plan()
    p["scenes"] = p["scenes"][1:-1]
    p["scenes"][0]["from"] = 0
    errs = plan.check(p)
    assert any("accroche" in e for e in errs) and any("carte de fin" in e for e in errs)


def test_format_inconnu_et_longueur_paysage():
    p = _plan()
    p["format"] = "carre"
    assert any("format" in e for e in plan.check(p))
    p["format"] = "paysage"
    assert any("pour le format paysage" in e for e in plan.check(p))


def test_expression_inconnue_refusee():
    p = copy.deepcopy(_plan())
    p["scenes"][1]["bonhomme"]["reactions"][0]["expr"] = "furieux"
    assert any("expression 'furieux'" in e for e in plan.check(p))


def test_reperes_de_temps(episode: Path):
    tl = load(episode)
    assert plan.check_refs(tl.plan, tl) == []
    p = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    p["scenes"][2]["at"][0] = "w:introuvable@L4"
    assert any("mot introuvable" in e for e in plan.check_refs(p, tl))


@pytest.mark.parametrize(("fmt", "size"), [("vertical", (1920, 1080)), ("paysage", (1080, 1920))])
def test_images_des_deux_formats(episode: Path, fmt: str, size):
    r = _renderer(episode, fmt)
    for t in stills_times(r)[::3]:
        img = r.frame(int(t * 30))
        assert img.shape[:2] == size
        assert img.mean() > 3          # pas une image noire : bonhomme et textes dessinés


def test_scenes_couvrent_la_video(episode: Path):
    r = _renderer(episode)
    assert r.scenes[0]["t0"] == 0
    assert all(a["t0"] < b["t0"] for a, b in zip(r.scenes, r.scenes[1:], strict=False))
    assert r.scenes[-1]["t1"] == pytest.approx(r.tl.dur)


def test_bruitages(episode: Path):
    cues = cli.cues(_renderer(episode))
    names = [c[1] for c in cues]
    assert "coins.wav" in names and "chime.wav" in names and names.count("tap.wav") == 5
    assert all(0 <= at <= 80 for at, _n, _g in cues)


def test_legende_finance():
    txt = cli.caption(_plan())
    assert "Sources :" in txt and "#lefricenclair" in txt
    assert "pas un conseil" in txt


def test_upload_refuse_voix_estimee(episode: Path):
    with pytest.raises(RuntimeError, match="voix estimée"):
        cli.upload(episode)


# ---------- la suite promise d'un épisode à l'autre ----------
def _serie(tmp_path: Path, *episodes: tuple[str, dict]) -> Path:
    root = tmp_path / "finance"
    for name, extra in episodes:
        d = root / name
        d.mkdir(parents=True)
        p = _plan()
        p["scenes"][-1]["next"] = extra.pop("next", p["scenes"][-1]["next"])
        p.update(extra)
        (d / "plan.json").write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    return root


def test_suite_promise_a_tenir(tmp_path: Path):
    root = _serie(tmp_path, ("2026-11-27-decouvert", {"next": "comment tenir jusqu'au 30"}),
                  ("2026-11-28-autre", {}))
    assert plan.pending_promise(root, "2026-11-28-autre") == ("2026-11-27-decouvert", "comment tenir jusqu'au 30")
    p = _plan()
    assert any("a promis « comment tenir jusqu'au 30 »" in e for e in plan.check_suite(p, root, "2026-11-28-autre"))
    p["suite_de"] = "2026-11-27-decouvert"
    assert plan.check_suite(p, root, "2026-11-28-autre") == []


def test_hors_suite_reannonce_la_promesse(tmp_path: Path):
    root = _serie(tmp_path, ("2026-11-27-decouvert", {"next": "comment tenir jusqu'au 30"}),
                  ("2026-11-28-impose", {"hors_suite": "sujet imposé", "next": "comment tenir jusqu'au 30"}))
    # la promesse du 27 reste due après l'épisode hors suite du 28
    assert plan.pending_promise(root) == ("2026-11-27-decouvert", "comment tenir jusqu'au 30")
    p = _plan()
    p["hors_suite"] = "sujet imposé"
    p["scenes"][-1]["next"] = "autre chose"
    assert any("réannoncer" in e for e in plan.check_suite(p, root, "2026-11-29-x"))


def test_episode_en_echec_ignore(tmp_path: Path):
    root = _serie(tmp_path, ("2026-11-27-decouvert", {"next": "comment tenir jusqu'au 30"}),
                  ("2026-11-28-rate", {"next": "autre promesse"}))
    (root / "2026-11-28-rate" / "PROBLEME.md").write_text("voix indisponible")
    assert plan.pending_promise(root) == ("2026-11-27-decouvert", "comment tenir jusqu'au 30")
    (root / "2026-11-27-decouvert" / "ESSAI.md").write_text("essai non publié")
    assert plan.pending_promise(root) is None


def test_premier_episode_sujet_libre(tmp_path: Path):
    root = tmp_path / "finance"
    root.mkdir()
    assert plan.pending_promise(root) is None
    assert "sujet libre" in cli.suite(root)


# ---------- Le Fric en Clair : accroche explosive ----------
def test_accroche_trop_longue_refusee():
    p = _plan()
    p["lines"][0]["text"] = "Aujourd'hui on va parler ensemble de ton découvert et de ce que ça coûte vraiment."
    p["scenes"][0]["title"] = "aujourd'hui on parle de ton découvert"
    errs = plan.check(p)
    assert any("10 mots au plus" in e for e in errs) and any("30 caractères" in e for e in errs)


def test_camera_coup_de_zoom_a_l_image_0(episode: Path):
    r = _renderer(episode)
    z0, dx0, _ = r.camera(r.scenes[0], 0.0)
    z1, _, _ = r.camera(r.scenes[0], 1.0)
    assert z0 > 1.15 and z1 < 1.05 and dx0 == 0.0


def test_impact_sonore_a_l_image_0(episode: Path):
    cues = cli.cues(_renderer(episode))
    assert cues[0] == (0.0, "boom.wav", 0.5)
    assert sum(1 for c in cues if c[1] == "whoosh.wav") == len(_plan()["scenes"]) - 1
    assert all((ROOT / "assets" / "finance" / "sfx" / n).exists() for _a, n, _g in cues)


def test_personnage_du_logo_toutes_poses():
    from auracontent.channels.finance import draw as D
    pen = D.Pen(600, 600)
    for e in D.EXPRS:
        for a in D.ARMS:
            D.figure(pen, 300, 560, 0.8, e, a, t=0.5)
    assert pen.image().getbbox() is not None
