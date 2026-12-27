"""Shorts : 10 accroches, vraie question, série du créateur (27/12/2026)."""
import pytest

from auracontent.channels.frontieres import lint

ACC = [f"Accroche numéro {i}" for i in range(9)] + ["Un empereur africain brise une armée"]


def _plan(**kw):
    return {"title": "t", "accroches": ACC, "hook": ["UN EMPEREUR AFRICAIN", "BRISE UNE ARMÉE"],
            "serie": {"nom": "La colonisation et les résistances africaines"},
            "caption": "Adoua, 1896. Ménélik devait-il faire la guerre pour un seul mot ? #histoire #ethiopie", **kw}


def _regles(plan, history=(), date="2026-12-28"):
    errs = lint.text_errors(plan, list(history), date)
    return {e.split("]")[0][1:] for e in errs} & {"accroche", "reaction", "serie"}


def test_short_complet_et_anciens_inchanges():
    assert not _regles(_plan())
    assert not _regles({"title": "t"}, date="2026-12-26")
    assert not _regles({"title": "t", "format": "long"})


@pytest.mark.parametrize("change,regle", [
    ({"accroches": ACC[1:]}, "accroche"), ({"hook": ["AUTRE CHOSE"]}, "accroche"),
    ({"accroches": ACC + ["un deux trois quatre cinq six sept huit neuf dix"]}, "accroche"),
    ({"caption": "Adoua. Tu connaissais cette histoire ? #histoire"}, "reaction"),
    ({"caption": "Lequel de ces hommes connaissais-tu ?"}, "reaction"), ({"caption": "Adoua, 1896."}, "reaction"),
    ({"serie": {"nom": "Ils ont dit non"}}, "serie"), ({"serie": None}, "serie")])
def test_refus(change, regle):
    assert _regles(_plan(**change)) == {regle}


def test_question_jamais_reprise():
    assert _regles(_plan(), [_plan()]) == {"reaction"}


def test_series_du_createur():
    noms = lint.series()
    assert len(noms) == 12 and "Le Mali, du Mandé à l'empire" in noms
