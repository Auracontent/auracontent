"""Scènes documentaires : table lumineuse, preuves côte à côte, balayage (30/12/2026)."""
import json

import cv2
import numpy as np
import pytest

from auracontent.channels.frontieres import frames, lint, scenes, timeline

TABLE = {"type": "table", "image": "a", "avec": ["b"], "loupe": [.4, .5, .3], "etiquette": "Négatif, 1936", "source": "Fonds X, 12"}
PREUVES = {"type": "preuves", "panneaux": [{"image": "a", "titre": "Le quai", "source": "X, 1", "cercle": [.5, .5, .1]},
                                           {"image": "b", "titre": "La gare", "source": "X, 2", "at": "L0+2", "cercle": [.5, .5, .1]}]}


@pytest.fixture(autouse=True)
def _short_after():
    yield
    frames.configure("short")


def _episode(tmp_path, shots, fmt="long"):
    (tmp_path / "img").mkdir(); (tmp_path / "voice").mkdir()
    rng = np.random.default_rng(1)
    for k in ("a", "b"):
        im = cv2.resize(rng.integers(60, 220, (30, 40, 3), np.uint8), (1600, 1200), interpolation=cv2.INTER_CUBIC)
        cv2.imwrite(str(tmp_path / "img" / f"{k}.jpg"), im)
    plan = {"format": fmt, "title": "t", "lines": [{"text": "Une phrase."}], "shots": shots, **({"style": "documentaire", "varie": True} if fmt == "long" else {})}
    (tmp_path / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    (tmp_path / "voice" / "timing.json").write_text(json.dumps({"duration": 24, "lines": [{"t0": 0, "t1": 23, "text": "Une phrase."}]}))
    return frames.Renderer(tmp_path, timeline.load(tmp_path))


@pytest.mark.parametrize("fmt", ["short", "long"])
def test_rendu_des_trois_scenes(tmp_path, fmt):
    r = _episode(tmp_path, [{**TABLE, "entre": [.5, .5, .8], "from": 0, "to": 8}, {**PREUVES, "from": 8, "to": 16},
                            {"type": "balayage", "image": "b", "from": 16, "to": "fin"}], fmt)
    for t in (.1, 2, 5, 7.9, 8.0, 10, 14, 16.1, 17.5, 22):
        fr = r.frame(int(t * 30))
        assert fr.shape == ((1080, 1920, 3) if fmt == "long" else (1920, 1080, 3)) and fr.dtype == np.uint8
    t = lambda s: r.shot_frame(r.shots[s], r.shots[s]["t0"] + 7.5)       # noqa: E731
    assert t(0).std() > 5                                                  # la loupe ouverte : l'archive remplit l'écran
    rouge = t(1); assert ((rouge[..., 0] - rouge[..., 1]) > 100).sum() > 500      # cercles et lien entre les sources
    debut, fin = r.shot_frame(r.shots[2], 16.05), r.shot_frame(r.shots[2], 22)
    assert debut.mean() < 0.4 * fin.mean()                                 # le sujet sort du noir
    assert np.array_equal(r.frame(90), r.frame(90))                        # même image à chaque rendu


def test_preuves_jamais_sur_ecran_vide(tmp_path):
    r = _episode(tmp_path, [{**PREUVES, "panneaux": [{**PREUVES["panneaux"][0], "at": "L0+5"}, PREUVES["panneaux"][1]], "from": 0, "to": "fin"}])
    assert r.shot_frame(r.shots[0], 0.4).max() > 100


def test_image_absente_refusee(tmp_path):
    with pytest.raises(ValueError, match="« zz » absente"):
        _episode(tmp_path, [{**TABLE, "avec": ["zz"], "from": 0, "to": "fin"}])


def test_problemes():
    ok = {"t0": 0, "t1": 8}
    assert not scenes.problemes({**TABLE, **ok}, True) and not scenes.problemes({**PREUVES, **ok}, False)
    for s, long in (({**TABLE, "t0": 0, "t1": 2}, True), ({**TABLE, **ok, "source": ""}, True), ({**TABLE, **ok, "loupe": [2, 0, .3]}, True),
                    ({**TABLE, **ok, "ligne": [0, 0, 1, 1], "entre": [.5, .5, .5]}, True),
                    ({**PREUVES, **ok, "panneaux": PREUVES["panneaux"][:1]}, True),
                    ({**PREUVES, **ok, "panneaux": [PREUVES["panneaux"][0]] * 2}, True),
                    ({**PREUVES, **ok, "panneaux": [*PREUVES["panneaux"], {"image": "c", "titre": "c", "source": "c"}]}, False),
                    ({"type": "balayage", **ok}, True)):
        assert scenes.problemes(s, long), s


def _regles(shots, date, fmt):
    shots = [{**s, "t0": 8. * k, "t1": 8. * k + 8} for k, s in enumerate(shots)]
    return [e for e in lint.check({"format": fmt, "title": "t", "lines": []}, shots, None, date)[0] if e.startswith("[scene]")]


def test_scenes_attendues_selon_la_date():
    im = {"image": "x", "keys": [[0, .5, .5, .5]]}
    assert not _regles([im], "2026-12-31", "short") and _regles([im], scenes.SINCE, "short")
    assert not _regles([im, TABLE, im], scenes.SINCE, "short")
    assert _regles([im, TABLE, PREUVES], scenes.SINCE, "short")            # deux scènes de suite
    bon = [im, TABLE, im, PREUVES, im, {"type": "balayage", "image": "y"}, im, TABLE, im]
    assert not _regles(bon, scenes.SINCE, "long") and _regles(bon[:3], scenes.SINCE, "long")


def test_loupe_trop_grossie():
    s = {**TABLE, "loupe": [.5, .5, .1]}
    assert scenes.nettete([s], lambda k: (1600, 1200), False) and not scenes.nettete([s], lambda k: (6000, 4000), False)


def test_jamais_de_reconstitution_comme_preuve():
    err = []
    scenes.controler({"reconstitutions": {"b": {}}}, [{"image": "x"}, TABLE], lambda r, m: err.append(m), None)
    assert len(err) == 1 and "reconstitution" in err[0]
