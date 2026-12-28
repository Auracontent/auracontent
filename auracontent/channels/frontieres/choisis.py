"""Shorts choisis par le créateur (28/12/2026) : un sujet par semaine, lu dans `episodes/frontieres/shorts_choisis.md`.

`python -m auracontent.channels.frontieres.choisis` dit au réalisateur du Short du jour quel sujet prendre, ou « libre » si la
liste est vide ou si celui de la semaine est déjà fait (docs/frontieres.md, section 14).
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

FICHIER = Path(__file__).resolve().parents[3] / "episodes" / "frontieres" / "shorts_choisis.md"
LIGNE = re.compile(r"^- \[(?P<etat>[ xX-])\]\s+(?P<texte>.+?)\s*$")
RESERVE = re.compile(r"\(semaine du (\d{4}-\d{2}-\d{2})\)")
FAIT = re.compile(r"→\s*`?(\d{4}-\d{2}-\d{2})-")


def _semaine(d: dt.date) -> tuple[int, int]:
    return d.isocalendar()[:2]


def _date(texte: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat(texte or "")
    except ValueError:
        return None


def lire(path: Path = FICHIER) -> list[dict]:
    """Les sujets dans l'ordre : etat (« » à faire, « x » fait, « - » reporté), texte, notes, semaine réservée, date du Short."""
    out: list[dict] = []
    if not path.exists():
        return out
    for brut in path.read_text(encoding="utf-8").splitlines():
        m = LIGNE.match(brut)
        if m:
            t = m["texte"]
            r, f = RESERVE.search(t), FAIT.search(t)
            out.append({"etat": m["etat"].lower().strip(), "texte": RESERVE.sub("", t).strip(), "notes": [],
                        "semaine": _date(r[1]) if r else None, "fait": _date(f[1]) if f else None})
        elif out and brut.startswith("  ") and brut.strip():
            out[-1]["notes"].append(brut.strip())
        elif brut.strip():
            continue
    return out


def candidats(sujets: list[dict], jour: dt.date) -> list[dict]:
    """Sujets possibles aujourd'hui, le premier à prendre ; [] si celui de la semaine est fait. Un sujet réservé à cette semaine
    passe devant, un sujet réservé à plus tard attend."""
    cette = _semaine(jour)
    if any(s["fait"] and _semaine(s["fait"]) == cette for s in sujets):
        return []
    libres = [s for s in sujets if s["etat"] == "" and not (s["semaine"] and _semaine(s["semaine"]) > cette)]
    return sorted(libres, key=lambda s: not (s["semaine"] and _semaine(s["semaine"]) == cette))


def main(argv=None) -> int:
    c = candidats(lire(), dt.datetime.now(dt.timezone.utc).date())
    if not c:
        print("libre : pas de sujet du créateur à faire aujourd'hui (liste vide ou sujet de la semaine déjà fait)")
        return 0
    print(f"SUJET DU CRÉATEUR POUR CETTE SEMAINE : {c[0]['texte']}")
    for n in c[0]["notes"]:
        print(f"   {n}")
    if c[1:]:
        print("Seulement si ses archives libres ou ses faits ne suffisent pas, le suivant : " + " | ".join(s["texte"] for s in c[1:3]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
