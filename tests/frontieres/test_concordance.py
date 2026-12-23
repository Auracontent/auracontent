"""L'image suit la voix (concordance.py) : les « non » sont signalés, et refusés au-delà de 15 %."""
from types import SimpleNamespace

from PIL import Image

from auracontent.channels.frontieres import concordance as C


def test_concordance(tmp_path, monkeypatch):
    tl = SimpleNamespace(dur=40.0, lines=[(0, 10, "Le roi monte à cheval."), (10, 20, "La bataille éclate à Kirina."),
                                          (20, 30, "Les griots chantent."), (30, 40, "Fin.")])
    r = SimpleNamespace(ep=tmp_path, plan={}, shots=[{"t0": 0, "t1": 10}, {"t0": 10, "t1": 20}, {"t0": 20, "t1": 30},
                                                     {"t0": 30, "t1": 40}])
    asked = []
    def ask(items):
        asked.append([(n, t) for n, _, t in items])
        return [{"plan": 0, "accord": "oui"}, {"plan": 1, "accord": "non", "vu": "un marché", "pourquoi": "pas de bataille"},
                {"plan": 2, "accord": "partiel"}, {"plan": 3, "accord": "oui"}]
    monkeypatch.setattr(C, "ask", ask)
    errs, warns = C.check(r, tl, lambda t: Image.new("RGB", (8, 8)), "2026-12-28")
    assert asked[0][1] == (1, "La bataille éclate à Kirina.")
    assert len(warns) == 1 and "un marché" in warns[0] and "bataille" in warns[0]
    assert errs and "1 plans sur 4" in errs[0]                       # 25 % > 15 %
    assert (tmp_path / "concordance.json").exists()
    assert C.check(r, tl, lambda t: Image.new("RGB", (8, 8)), "2026-12-20")[0] == []   # avant la règle : averti
    r.plan = {"lint_ok": {"concordance": "plans d'ambiance voulus"}}
    assert C.check(r, tl, lambda t: Image.new("RGB", (8, 8)), "2026-12-28")[0] == []
    monkeypatch.setattr(C, "ask", lambda items: [])
    e, w = C.check(r, tl, lambda t: Image.new("RGB", (8, 8)), "2026-12-28")
    assert e == [] and "indisponible" in w[0]                       # sans Gemini : rien de bloqué
