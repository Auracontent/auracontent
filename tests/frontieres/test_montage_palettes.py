"""Montage du format long (transitions qui suivent le récit, images qui bougent) et palettes musicales par région."""
import json
from pathlib import Path

import numpy as np
import pytest

from auracontent.channels.frontieres import frames, lint, palettes, score, timeline

from .test_frontieres import _episode

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _short_after():
    yield
    frames.configure("short")


def _long_episode(tmp_path):
    ep = _episode(tmp_path, [
        {"from": 0, "to": "L0@0.5", "image": "a", "keys": [[0, .5, .5, .8], [1, .5, .5, .8]]},
        {"from": "L0@0.5", "to": "L1", "image": "a", "keys": [[0, .4, .5, .7], [1, .45, .5, .6]]},
        {"from": "L1", "to": "fin", "image": "a", "keys": [[0, .5, .5, .9], [1, .5, .5, .9]]}])
    plan = json.loads((ep / "plan.json").read_text())
    plan["format"] = "long"; plan["lines"][1]["repere"] = "La suite"
    (ep / "plan.json").write_text(json.dumps(plan, ensure_ascii=False))
    return ep


def test_transitions_du_format_long(tmp_path):
    ep = _long_episode(tmp_path)
    tl = timeline.load(ep); r = frames.Renderer(ep, tl)
    assert [k for k, _ in r.trans] == ["cut", "fondu", "noir"]       # repère YouTube = passage par le noir
    assert r.swooshes() == [r.shots[2]["t0"]]                         # un seul souffle, pas un par plan
    t = r.shots[2]["t0"]
    dark = r.frame(int(round(t * timeline.FPS)))
    mid = r.frame(int(round((t + 1.5) * timeline.FPS)))
    assert dark.mean() < mid.mean() * 0.35                            # au raccord : presque noir


def test_short_inchange(tmp_path):
    ep = _episode(tmp_path, [{"from": 0, "to": "L1", "image": "a", "keys": [[0, .5, .5, 1]]},
                             {"from": "L1", "to": "fin", "image": "a", "keys": [[0, .5, .5, 1]]}])
    r = frames.Renderer(ep, timeline.load(ep))
    assert r.trans == [("cut", 0.0), ("fondu", 0.22)] and r.swooshes() is None


def test_image_figee_pousse_doucement(tmp_path):
    ep = _long_episode(tmp_path)
    plan = json.loads((ep / "plan.json").read_text())
    plan["lines"].append({"text": "Une très longue phrase pour que le dernier plan dure."})
    (ep / "plan.json").write_text(json.dumps(plan, ensure_ascii=False))
    (ep / "voice" / "timing.json").write_text(json.dumps({"duration": 20.0, "lines": [
        {"t0": 0, "t1": 2, "text": "a"}, {"t0": 2.5, "t1": 5, "text": "b"}, {"t0": 5.5, "t1": 20, "text": "c"}]}))
    r = frames.Renderer(ep, timeline.load(ep))
    last = r.shots[-1]
    assert last["keys"][-1][3] < last["keys"][0][3] * 0.95            # 0,9 -> ~0,81 : la caméra avance


def test_regle_rythme():
    shots = [{"type": "image", "image": "a", "keys": [[0, .5, .5, .6]], "t0": 0, "t1": 15},
             {"type": "map", "t0": 15, "t1": 20}]
    _, warnings = lint.check({"format": "long", "title": "Un titre", "lines": []}, shots)
    assert any("[rythme]" in w for w in warnings)


@pytest.mark.parametrize("plan, region", [
    ({"title": "Béhanzin a brûlé son palais d'Abomey"}, "golfe"),
    ({"title": "Mansa Moussa, l'homme le plus riche", "lines": [{"text": "Le Mali de Kankan Moussa."}]}, "sahel"),
    ({"title": "Adoua 1896 : l'Éthiopie de Ménélik bat l'Italie"}, "ethiopie"),
    ({"title": "Le Grand Zimbabwe"}, "australe"),
    ({"title": "Ranavalona, reine de Madagascar"}, "madagascar"),
    ({"title": "Hannibal et Carthage"}, "nord"),
    ({"title": "Kimpa Vita, prophétesse du Kongo"}, "centre"),
    ({"title": "Kilwa, la cité d'or swahilie"}, "swahili"),
    ({"title": "Un royaume oublié"}, "sahel"),
    ({"title": "Abomey", "music": {"region": "nord"}}, "nord"),
])
def test_region_devinee(plan, region):
    assert palettes.infer_region(plan) == region


def test_behanzin_sonne_golfe_de_guinee():
    plan = json.loads((ROOT / "episodes/frontieres/longs/2026-12-12-behanzin-palais-en-feu/plan.json").read_text())
    assert palettes.infer_region(plan) == "golfe"


def _tl(region, dur=8.0):
    lines = [(timeline.LEAD_IN + 4 * i, timeline.LEAD_IN + 4 * i + 3.5, f"Phrase {i}.") for i in range(int(dur // 4))]
    plan = {"title": "x", "music": {"region": region, "sections": [[0, "fin", "mineur", 4.0, 3]]}}
    tl = timeline.Timeline(plan=plan, lines=lines, vo_end=lines[-1][1]); tl.words = timeline.split_words(tl.lines)
    return tl


@pytest.mark.parametrize("region", list(palettes.PALETTES))
def test_chaque_palette_joue_en_stereo(region):
    mus, _ = score.compose(_tl(region), [], [])
    assert mus.ndim == 2 and mus.shape[1] == 2 and np.isfinite(mus).all()
    assert np.sqrt(np.mean(mus ** 2)) > 1e-4
    assert np.corrcoef(mus[:, 0], mus[:, 1])[0, 1] < 0.95            # une vraie image stéréo


def test_deux_regions_ne_sonnent_pas_pareil():
    a, _ = score.compose(_tl("sahel"), [], [])
    b, _ = score.compose(_tl("nord"), [], [])
    n = min(len(a), len(b))
    assert abs(np.corrcoef(a[:n, 0], b[:n, 0])[0, 1]) < 0.3
