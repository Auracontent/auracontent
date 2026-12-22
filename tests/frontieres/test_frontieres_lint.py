"""Règles éditoriales des shorts d'archives (auracontent/channels/frontieres/lint.py)."""
import pytest

from auracontent.channels.frontieres import lint


@pytest.mark.parametrize("text", [
    "Le 11 novembre 1918, l'armistice est signé à 5 h 15 du matin.",
    "En 1420, Champtoceaux est rasée.",
    "1789. La Bastille tombe.",
    "Le 14 juillet 1900, Paris inaugure une gare.",
    "Au printemps 1940, un berger trouve une grotte.",
    "Dans les années 1930, un journal disparaît.",
    "Novembre 1918 : la guerre finit.",
    "Abomey, novembre 1892. Dans la nuit, le roi Béhanzin fait mettre le feu à son propre palais.",
    "Saint-Louis du Sénégal, le 6 février 1842, naît un futur général.",
])
def test_date_openings_are_caught(text):
    assert lint.opens_on_date(text)


@pytest.mark.parametrize("text", [
    "Il meurt quinze minutes avant la fin de la guerre.",
    "La France a fêté une victoire qui n'a jamais existé.",
    "Nungesser et Coli ne sont jamais arrivés.",
    "Tout le monde chante qu'on y danse, sur le pont d'Avignon.",
    "8 millions de francs pour un fort qui n'a presque jamais servi.",   # un chiffre, pas une date
    "La tour Eiffel devait disparaître en 1909.",                        # la date vient après le paradoxe
])
def test_paradox_openings_pass(text):
    assert not lint.opens_on_date(text)


def _plan(**kw):
    plan = {"lines": [{"text": "Il meurt quinze minutes avant la fin de la guerre."}],
            "title": "Il meurt 15 minutes avant la fin de la guerre… et on change sa date",
            "header": "15 MIN AVANT L'ARMISTICE · 1918", "end_title": "AUGUSTIN TRÉBUCHON"}
    plan.update(kw)
    return plan


def _shots(first_h=0.5, map_at=2.5, repeat=1):
    shots = [{"type": "image", "image": "tre", "keys": [[0, 0.5, 0.3, first_h]], "t0": 0.0, "t1": map_at},
             {"type": "map", "t0": map_at, "t1": map_at + 3}]
    t = map_at + 3
    for _ in range(repeat):
        shots.append({"type": "image", "image": "carre", "keys": [[0, 0.5, 0.5, 0.8]], "t0": t, "t1": t + 3}); t += 3
    shots.append({"type": "image", "image": "tre", "keys": [[0, 0.5, 0.3, 0.6]], "t0": t, "t1": t + 3})
    return shots


def test_good_plan_has_no_error():
    errors, warnings = lint.check(_plan(), _shots())
    assert errors == [] and warnings == []


def test_trebuchon_as_published_is_refused():
    plan = _plan(lines=[{"text": "Le 11 novembre 1918, l'armistice est signé à 5 h 15 du matin."}],
                 header="AUGUSTIN TRÉBUCHON · 1918")
    errors, warnings = lint.check(plan, _shots(first_h=0.58, map_at=99, repeat=3))
    rules = {e.split("]")[0][1:] for e in errors}
    assert rules == {"date", "repetition"}               # 22/12/2026 : la carte n'est plus obligatoire
    assert any(w.startswith("[bandeau]") for w in warnings)


def test_wide_first_shot_and_bad_titles():
    errors, _ = lint.check(_plan(title="🚫💸 Le secret de la Bourse de Paris dévoilé ! #shorts"), _shots(first_h=0.9))
    assert any(e.startswith("[ouverture]") for e in errors)
    assert sum(e.startswith("[titre]") for e in errors) == 2   # emoji/hashtag + mot interdit


def test_justified_exception_becomes_warning():
    errors, warnings = lint.check(_plan(lint_ok={"repetition": "la même gravure, voulue"}), _shots(repeat=3))
    assert errors == [] and any("exception" in w for w in warnings)


def test_relief_shot_with_strong_zoom_is_refused():
    shots = _shots()
    shots[0]["keys"] = [[0, 0.5, 0.3, 0.6], [1, 0.5, 0.2, 0.4]]          # Napoléon, Colonne Vendôme (2/12)
    errors, _ = lint.check(_plan(), shots)
    assert any(e.startswith("[relief]") for e in errors)
    shots[0]["keys"] = [[0, 0.5, 0.3, 0.55], [1, 0.5, 0.28, 0.48]]       # cadrage presque fixe : accepté
    errors, _ = lint.check(_plan(), shots)
    assert not any(e.startswith("[relief]") for e in errors)
    shots[0]["keys"] = [[0, 0.5, 0.3, 0.6], [1, 0.5, 0.2, 0.4]]; shots[0]["fx"] = {"depth": 0}   # relief retiré
    assert not any(e.startswith("[relief]") for e in lint.check(_plan(), shots)[0])


def test_tight_relief_shot_is_refused_except_first():
    shots = _shots()
    extra = dict(shots[-1]); extra["fx"] = {"depth": 1}
    extra["keys"] = [[0, 0.5, 0.45, 0.65], [1, 0.5, 0.44, 0.62]]        # maréchal Ney (5/12) : visage plein cadre
    shots.append(extra)
    errors, _ = lint.check(_plan(), shots)
    assert any(e.startswith("[relief_cadrage]") for e in errors)
    extra["keys"] = [[0, 0.5, 0.45, 0.95], [1, 0.5, 0.44, 0.88]]        # cadrage large : le fond se voit
    assert not any(e.startswith("[relief_cadrage]") for e in lint.check(_plan(), shots)[0])
    extra["keys"] = [[0, 0.5, 0.45, 0.65], [1, 0.5, 0.44, 0.62]]; extra["fx"] = {"depth": 0}   # gros plan sans relief
    assert not any(e.startswith("[relief_cadrage]") for e in lint.check(_plan(), shots)[0])
    first = _shots()                                                      # le 1er plan reste serré (règle d'ouverture)
    assert not any(e.startswith("[relief_cadrage]") for e in lint.check(_plan(), first)[0])


def test_tics_formule_toute_faite():
    plan = _plan()
    plan["lines"] = plan["lines"] + [{"text": "Sauf que…"}, {"text": "Et pourtant, personne ne bouge."}]
    errors, _ = lint.check(plan, _shots(), history=[])
    assert sum(e.startswith("[tic]") for e in errors) == 2
    assert not any(e.startswith("[tic]") for e in lint.check(plan, _shots())[0])   # ancien épisode : pas contrôlé


def test_tics_phrase_courte_qui_revient():
    hist = [{"lines": [{"text": "Rien."}]}, {"lines": [{"text": "Rien !"}]}, {"lines": [{"text": "Le pont tient."}]}]
    plan = _plan()
    plan["lines"] = plan["lines"] + [{"text": "Rien."}, {"text": "Le pont tient."}]
    errors, _ = lint.check(plan, _shots(), history=hist)
    tic = [e for e in errors if e.startswith("[tic]")]
    assert len(tic) == 1 and "Rien" in tic[0]


def test_nouvel_episode_court_et_boucle():
    plan = _plan()
    plan["lines"] = [{"text": "mot " * 12}] * 11                    # 132 mots : accepté, la durée suit l'histoire
    assert not any(e.startswith("[longueur]") for e in lint.check(plan, _shots(), history=[])[0])
    plan["lines"] = [{"text": "mot " * 12}] * 40                    # 480 mots : plus de 3 min, plus un Short
    errors, _ = lint.check(plan, _shots(), history=[])
    assert any(e.startswith("[longueur]") for e in errors)
    assert not any(e.startswith("[longueur]") for e in lint.check(plan, _shots())[0])   # ancien épisode : pas contrôlé


def test_texte_controle_avant_la_voix():
    plan = _plan()
    plan["lines"] = plan["lines"] + [{"text": "Sauf que…"}]
    assert any(e.startswith("[tic]") for e in lint.text_errors(plan, []))
    assert lint.text_errors(_plan(), []) == [] or all(not e.startswith("[tic]") for e in lint.text_errors(_plan(), []))


def test_premier_plan_trop_court():
    """Le sujet de la 1re phrase doit se voir : 0,6 s avant la carte ne suffit pas."""
    shots = _shots(map_at=0.6)
    errors, _ = lint.check(_plan(), shots)
    assert any(e.startswith("[ouverture]") and "0.6 s" in e for e in errors)
    assert not [e for e in lint.check(_plan(), _shots(map_at=2.5))[0] if e.startswith("[ouverture]")]


def test_un_short_reste_un_short():
    """22/12/2026 : durée libre, mais jamais au-delà de 170 s (YouTube : 3 min pour un Short), même avec lint_ok."""
    shots = _shots()
    shots[-1] = dict(shots[-1], t1=175.0)
    errors, _ = lint.check(_plan(lint_ok={"longueur": "histoire longue", "duree": "histoire longue"}), shots)
    assert any(e.startswith("[duree]") for e in errors)
    shots[-1]["t1"] = 120.0
    assert not any(e.startswith("[duree]") for e in lint.check(_plan(), shots)[0])
