"""Série « 101 départements » : accroche courte, retournement tardif, promesse tenue (29/12/2026)."""
import copy

import pytest

from auracontent.channels.mystery import lint

TEXTES = ["Ce wagon a humilié deux pays.", "11 novembre 1918. À l'intérieur, l'Allemagne vaincue signe l'armistice.",
          "22 ans plus tard, Hitler gagne. Et il exige le même wagon.", "Il le fait sortir du musée et remettre au même endroit.",
          "Cette fois, c'est la France qui signe.", "Aujourd'hui, tu peux visiter ce wagon, dans la forêt de Compiègne.",
          "Ce n'est pas le vrai.", "Le vrai a brûlé en Allemagne, en 1945.",
          "Prochain épisode, à Paris : l'homme qui a vendu la tour Eiffel."]
REGLES = {"serie", "accroche", "retournement", "promesse", "aujourdhui", "boucle", "tic", "date"}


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
