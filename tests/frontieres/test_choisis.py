"""Shorts choisis par le créateur : un par semaine, dans l'ordre, semaine réservée respectée (28/12/2026)."""
import datetime as dt

from auracontent.channels.frontieres import choisis, lint

J = dt.date(2026, 12, 29)


def _lire(tmp_path, texte):
    f = tmp_path / "l.md"; f.write_text(texte, encoding="utf-8")
    return choisis.lire(f)


def _textes(s, jour=J):
    return [x["texte"] for x in choisis.candidats(s, jour)]


def test_ordre_notes_et_exemple_ignore(tmp_path):
    s = _lire(tmp_path, "    - [ ] exemple\n\n- [-] Reporté\n- [ ] A — choc\n  - images : x\n- [ ] B\n")
    assert _textes(s) == ["A — choc", "B"] and choisis.candidats(s, J)[0]["notes"] == ["- images : x"]


def test_un_seul_par_semaine(tmp_path):
    s = _lire(tmp_path, "- [x] A → 2026-12-28-a\n- [ ] B\n")
    assert _textes(s) == [] and _textes(s, dt.date(2027, 1, 3)) == []        # dimanche de la même semaine
    assert _textes(s, dt.date(2027, 1, 4)) == ["B"]


def test_semaine_reservee(tmp_path):
    s = _lire(tmp_path, "- [ ] A\n- [ ] C (semaine du 2027-01-18)\n")
    assert _textes(s) == ["A"]
    assert _textes(s, dt.date(2027, 1, 20)) == ["C", "A"]
    assert _textes(s, dt.date(2027, 2, 1)) == ["A", "C"]                     # semaine passée : reste à faire


def test_absente_ou_vide(tmp_path):
    assert choisis.lire(tmp_path / "rien.md") == [] and choisis.candidats([], J) == []


def test_liste_du_depot():
    s = choisis.lire()
    noms = lint.series()
    for x in s:
        for n in x["notes"]:
            if n.startswith("- série : "):
                assert n.removeprefix("- série : ") in noms, n
