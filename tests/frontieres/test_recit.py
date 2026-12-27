"""Épisodes longs : une question, des scènes, plusieurs voix, un doute, et le contrôle image / voix obligatoire (27/12/2026)."""
import copy
import json
from types import SimpleNamespace

import pytest
from PIL import Image

from auracontent.channels.frontieres import cli, documentaire
from auracontent.channels.frontieres import concordance as C
from auracontent.channels.frontieres import lint


def _plan():
    lines = [{"text": f"Phrase numéro {i}."} for i in range(40)]
    lines[3]["text"] = "Que coûte un non à la France ?"
    lines[10] = {"parole": "a", "text": "…"}
    lines[12] = {"parole": "b", "text": "…"}
    lines[20] = {"text": "Il écrit : « Nous partirons. »", "repere": "Le départ"}
    q = ("ou", "qui", "decision")
    return {"format": "long", "style": "documentaire", "title": "t", "lines": lines, "recit": {
        "question": "Que coûte un non à la France ?",
        "point_de_vue": "Raconté depuis Conakry, pour montrer le prix concret d'un refus.",
        "parties": [{"repere": "Le départ", "repond": "le prix commence le jour même du vote"}],
        "scenes": [{"ligne": n, **dict.fromkeys(q, "x")} for n in (0, 8, 18, 30)],
        "voix": [{"ligne": 10, "qui": "Sékou Touré", "camp": "Guinée"}, {"ligne": 12, "qui": "de Gaulle", "camp": "France"},
                 {"ligne": 20, "qui": "un gouverneur", "camp": "France", "source": "lettre, 1958"}],
        "doute": {"ligne": 25, "source": "un historien, 2010"}}}


def _regles(plan, date="2026-12-28"):
    return {e.split("]")[0][1:] for e in lint.text_errors(plan, [], date)} & {"recit", "scenes", "temoins", "doute"}


def test_recit_complet_et_anciens_inchanges():
    assert not _regles(_plan())
    assert documentaire.appliquer(_plan())["recit"]                      # gardé par le style
    vide = {**_plan(), "recit": None}
    assert _regles(vide) == {"recit"} and not _regles(vide, "2026-12-27")


@pytest.mark.parametrize("cle,valeur,regle", [
    ("question", "Que coûte un refus ?", "recit"), ("question", "Que coûte un non à la France", "recit"),
    ("point_de_vue", "Depuis Conakry", "recit"), ("parties", [], "recit"), ("scenes", [], "scenes"), ("doute", None, "doute"),
    ("voix", [], "temoins"), ("doute", {"ligne": 99, "source": "x"}, "doute")])
def test_refus(cle, valeur, regle):
    p = _plan(); p["recit"][cle] = valeur
    assert _regles(p) == {regle}


def test_voix_lue_sans_source_un_seul_camp_ou_sans_enregistrement():
    p = _plan(); del p["recit"]["voix"][2]["source"]
    assert _regles(p) == {"temoins"}
    p = _plan(); p["recit"]["voix"][0]["camp"] = "France"
    assert _regles(p) == {"temoins"}
    p = _plan(); p["lines"][12] = {"text": "Il dit : « Non. »"}; p["recit"]["voix"][1]["source"] = "discours, 1958"
    assert _regles(p) == {"temoins"}
    assert not _regles({**p, "note_voix_archives": "écouté : rien de libre"})


@pytest.fixture
def film(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "ATTENTE", 0)
    tl = SimpleNamespace(dur=200.0, lines=[(10 * i, 10 * i + 10, f"Phrase {i}.") for i in range(20)])
    r = SimpleNamespace(ep=tmp_path, plan={"format": "long"},
                        shots=[{"t0": 10 * i, "t1": 10 * i + 10, "image": f"a{i}"} for i in range(20)])
    return r, lambda date="2026-12-28": C.check(r, tl, lambda t: Image.new("RGB", (8, 8)), date)


def test_controle_obligatoire_repris_ou_il_en_etait(film, monkeypatch):
    r, check = film
    appels = []

    def ask(limite):
        def f(items):
            appels.append([n for n, _, _ in items])
            return [{"plan": n, "accord": "oui", "vu": "x"} for n, _, _ in items if n < limite]
        return f
    monkeypatch.setattr(C, "ask", ask(8))
    with pytest.raises(C.Incomplet) as e:
        check()
    assert len(e.value.manquants) == 12
    assert check("2026-12-25") == ([], [])                                 # épisodes d'avant : jamais bloqués
    monkeypatch.setattr(C, "ask", ask(8))
    with pytest.raises(C.Incomplet):
        check()
    appels.clear(); monkeypatch.setattr(C, "ask", ask(99))
    assert check() == ([], []) and sorted(sum(appels, [])) == list(range(8, 20))    # seulement les manquants
    r.shots[2]["image"] = "autre"; appels.clear()
    check()
    assert appels == [[2]]                                                  # image changée : jugée de nouveau


def test_plans_juges_par_le_realisateur_et_seuil(film, monkeypatch):
    r, check = film
    monkeypatch.setattr(C, "ask", lambda items: [])
    with pytest.raises(C.Incomplet):
        check()
    f = r.ep / "concordance.json"
    d = json.loads(f.read_text())
    for x in d:
        x.update(accord="oui", vu="x", par="realisateur")
    f.write_text(json.dumps(d))
    assert check() == ([], [])
    e = copy.deepcopy(d)
    for x in e[:2]:
        x["accord"] = "non"
    f.write_text(json.dumps(e))
    assert "8%" in check()[0][0]                                            # 10 % > 8 %


def test_stills_attend_puis_rend_la_main(tmp_path, monkeypatch):
    """Code 75 deux fois (comme la voix à finir), puis refus expliqué au réalisateur."""
    (tmp_path / "plan.json").write_text("{}")
    r = SimpleNamespace(ep=tmp_path, fmt="long", plan={"format": "long"}, shots=[], stamps=[],
                        frame=lambda n: __import__("numpy").zeros((9, 16, 3), "uint8"))
    monkeypatch.setattr(cli, "load", lambda ep: SimpleNamespace(dur=10.0))
    monkeypatch.setattr(cli, "Renderer", lambda ep, tl: r)
    monkeypatch.setattr(cli, "check_plan", lambda r: None)

    def incomplet(*a):
        raise C.Incomplet([1, 2], 10)
    monkeypatch.setattr(C, "check", incomplet)
    marque = tmp_path / cli.IMAGES_A_VERIFIER
    assert cli.main([str(tmp_path), "stills"]) == cli.VOIX_INCOMPLETE and marque.exists()
    assert cli.main([str(tmp_path), "stills"]) == cli.VOIX_INCOMPLETE
    with pytest.raises(SystemExit, match="Réalisateur"):
        cli.main([str(tmp_path), "stills"])
    assert not marque.exists()
    assert cli.main([str(tmp_path), "stills"]) == cli.VOIX_INCOMPLETE
    monkeypatch.setattr(C, "check", lambda *a: ([], []))
    assert cli.main([str(tmp_path), "stills"]) == 0 and not marque.exists()
