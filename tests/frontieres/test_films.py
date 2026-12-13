"""Films d'archives libres : seulement des vidéos libres, réelles (pas d'IA) et nettes ; extraits rendus dans la vidéo."""
import json
import subprocess

import numpy as np
import pytest

from auracontent.channels.frontieres import films, frames, lint, timeline

from .test_frontieres import _episode

OK = {"mediatype": "VIDEO", "license": "Public domain", "height": 480, "duration": 300.0, "derivatives": [],
      "text": "File:Dahomey 1931.webm Film documentaire"}


def test_film_libre_et_net_accepte():
    assert films.check("File:Dahomey 1931.webm", OK) == []


@pytest.mark.parametrize("change, motif", [
    ({"license": "Fair use"}, "licence"),
    ({"license": "CC BY-NC-SA 4.0"}, "licence"),
    ({"license": ""}, "licence"),
    ({"text": "Old footage, AI upscaled and colorized"}, "IA"),
    ({"text": "Film colorisé par intelligence artificielle"}, "IA"),
    ({"height": 240}, "lignes"),
    ({"mediatype": "AUDIO"}, "pas une vidéo"),
])
def test_film_refuse(change, motif):
    why = films.check("File:X.webm", {**OK, **change})
    assert why and motif in " ".join(why)


def test_meilleure_version_proche_de_1080p():
    m = {**OK, "url": "orig", "size": 10, "derivatives": [
        {"src": "a240", "height": 240}, {"src": "a720", "height": 720}, {"src": "a2160", "height": 2160},
        {"src": "a1080", "height": 1080}]}
    assert films.sources_for(m) == ["a1080", "a720", "a2160", "orig"]


def test_debut_en_minutes():
    assert films.parse_start("1:23.5") == 83.5 and films.parse_start(12) == 12.0 and films.parse_start("0:01:00") == 60


def _shots(film_s=6.0, total=60.0, speed=1.0, twice=False):
    shots = [{"type": "image", "image": "a", "keys": [[0, .5, .5, .6]], "t0": 0, "t1": 10},
             {"type": "map", "t0": 10, "t1": 20},
             {"type": "film", "film": "f", "start": 5, "speed": speed, "t0": 20, "t1": 20 + film_s}]
    if twice:
        shots.append({"type": "film", "film": "f", "start": 5, "t0": 30, "t1": 33})
    shots.append({"type": "image", "image": "a", "keys": [[0, .5, .5, .6]], "t0": 40, "t1": total})
    return shots


def _film_errors(**kw):
    plan = {"title": "Le roi et le film", "films": {"f": "File:F.webm"}, "lines": [{"text": "Une phrase."}]}
    errors, _ = lint.check(plan, _shots(**kw))
    return [e for e in errors if e.startswith("[film]")]


def test_regles_des_films():
    assert _film_errors() == []
    assert _film_errors(film_s=15)                       # trop long
    assert _film_errors(speed=2)                         # jamais accéléré
    assert _film_errors(twice=True)                      # même passage deux fois
    assert _film_errors(film_s=12, total=30)             # plus de 30 % de la vidéo


def _fake_film(path, seconds=20):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size=640x480:rate=25:duration={seconds}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)


def test_extrait_et_rendu_d_un_plan_filme(tmp_path, monkeypatch):
    src = tmp_path / "source.mp4"; _fake_film(src)
    ep = tmp_path / "ep"; ep.mkdir()
    _episode(ep, [{"from": 0, "to": "L1", "type": "film", "film": "f", "start": "0:03"},
                  {"from": "L1", "to": "fin", "type": "film", "film": "f", "start": 8, "cadre": "entier", "speed": 0.5}])
    plan = json.loads((ep / "plan.json").read_text())
    plan["films"] = {"f": "File:F.webm"}
    (ep / "plan.json").write_text(json.dumps(plan))
    monkeypatch.setattr(films, "info", lambda titles: {"File:F.webm": {**OK, "url": str(src), "page": "p", "author": "NARA"}})
    monkeypatch.setattr(films.time, "sleep", lambda s: None)
    credits = {}
    assert films.fetch(ep, plan, credits) == []
    assert credits["film:f"]["license"] == "Public domain"
    seg = ep / "film" / films.segment_name("f", 3.0)
    info = films.probe(seg)
    assert info["height"] == 480 and info["frames"] >= films.FPS * 10    # 30 i/s, sans changer la définition
    try:
        tl = timeline.load(ep); r = frames.Renderer(ep, tl)
        a, b = r.frame(10), r.frame(11)
        assert a.shape == (frames.H, frames.W, 3) and a.std() > 10
        assert np.abs(a.astype(int) - b.astype(int)).mean() > 0.5        # le film bouge d'une image à l'autre
        last = r.frame(tl.nframes - 1)
        assert last.shape == (frames.H, frames.W, 3)
    finally:
        frames.configure("short")


def test_extrait_absent_ou_trop_court(tmp_path):
    ep = _episode(tmp_path, [{"from": 0, "to": "fin", "type": "film", "film": "f", "start": 0}])
    with pytest.raises(ValueError, match="fetch"):
        frames.Renderer(ep, timeline.load(ep))
