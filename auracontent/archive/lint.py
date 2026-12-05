"""Règles éditoriales d'un short d'archives, vérifiées avant la planche (`cli <épisode> stills`).

Elles viennent des chiffres de la chaîne (YouTube Studio, novembre 2026) et des chaînes d'histoire qui font des
centaines de milliers de vues (docs/archive_shorts.md, sections 3, 6 et 10) :
- ouvrir sur une date fait partir les gens (« 11 novembre 1918, 10 h 45 » : 60,6 % ont continué ; le paradoxe
  « La France a fêté une victoire qui n'a jamais existé » : 72,8 %) ;
- la première image doit se comprendre sans le son : un sujet en gros plan, pas un paysage lointain ;
- une carte dans les 4 premières secondes : le spectateur cherche si c'est près de chez lui ;
- une même archive pas plus de deux fois ;
- titre sans « secret », sans emoji ni hashtag (YouTube : 36 % pour « Découvrez le secret… ») ;
- un plan en relief garde un cadrage presque fixe : un fort zoom écrase le relief (Colonne Vendôme, 2/12) ;
- un plan en relief (hors 1er plan) est cadré large (`h` ≥ 0,85) : le fond doit se voir autour du sujet, sinon le
  glissement du premier plan passe pour un simple panoramique (maréchal Ney, 5/12 : visage plein cadre à h = 0,65).

`errors` bloque la planche (le réalisateur corrige plan.json) ; `warnings` est affiché pour qu'il juge.
Une exception justifiée s'écrit dans plan.json : `"lint_ok": {"map": "raison", ...}` (clé = règle).
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

MONTHS = ("janvier", "février", "fevrier", "mars", "avril", "mai", "juin", "juillet", "août", "aout", "septembre",
          "octobre", "novembre", "décembre", "decembre")
# « Le 11 novembre 1918, … », « En 1420, … », « 1789. », « Au printemps 1940, … », « Dans les années 1930, … »
DATE_OPENING = re.compile(
    r"^\s*(?:(?:le|en|au|à|a|dans|vers|depuis|dès|des)\b[^,.:]{0,25}?)?(?:\d{1,2}(?:er)?\s+(?:" + "|".join(MONTHS)
    + r")\b|\b\d{3,4}\b|\b(?:" + "|".join(MONTHS) + r")\b)", re.IGNORECASE)
MAP_BEFORE = 4.0          # secondes
FIRST_SHOT_MAX_H = 0.65   # part de l'image visible au premier instant (1 = image entière)
MAX_IMAGE_USES = 2
RELIEF_MIN_H = 0.85      # plan en relief : cadrage assez large pour voir le fond (sauf le 1er plan)
MAX_TITLE = 70
BANNED_TITLE = ("secret", "découvrez", "decouvrez", "mystère", "mystere", "caché", "cache ", "dévoil", "devoil",
                "incroyable", "hallucinant")


def _has_emoji(text: str) -> bool:
    return any(unicodedata.category(c) in ("So", "Sk", "Cs") or 0x1F000 <= ord(c) <= 0x1FFFF for c in text)


def opens_on_date(text: str) -> bool:
    """La phrase commence-t-elle par une date (jour, mois ou année) dans ses premiers mots ?"""
    head = " ".join(text.split()[:6])
    return bool(DATE_OPENING.match(head))


def check(plan: dict, shots: list[dict]) -> tuple[list[str], list[str]]:
    """(erreurs, avertissements) pour un plan dont les plans `shots` ont leurs temps `t0`/`t1` résolus."""
    errors, warnings = [], []
    ok = plan.get("lint_ok", {}) or {}

    def err(rule: str, msg: str) -> None:
        (warnings if rule in ok else errors).append(f"[{rule}] {msg}" + (f" (exception : {ok[rule]})" if rule in ok else ""))

    lines = plan.get("lines", [])
    if lines and opens_on_date(lines[0].get("text", "")):
        err("date", f"la 1re phrase ouvre sur une date (« {lines[0]['text'][:50]} ») : ouvre sur le paradoxe, "
                    "la date vient après")

    if shots:
        s0 = shots[0]
        if s0.get("type", "image") == "image" and s0.get("keys"):
            h = float(s0["keys"][0][3])
            if h > FIRST_SHOT_MAX_H:
                err("ouverture", f"1er plan trop large (h = {h:g} > {FIRST_SHOT_MAX_H}) : le sujet doit remplir "
                                 "au moins la moitié de l'écran dès la 1re image")
        maps = [s for s in shots if s.get("type") == "map"]
        if not maps or maps[0]["t0"] > MAP_BEFORE:
            when = f"à {maps[0]['t0']:.1f} s" if maps else "absente"
            err("map", f"carte {when} : il faut un plan `map` qui situe le lieu avant {MAP_BEFORE:g} s")

    uses = Counter(s.get("image") for s in shots if s.get("image"))
    for key, n in uses.items():
        if n > MAX_IMAGE_USES:
            err("repetition", f"l'archive « {key} » revient {n} fois (maximum {MAX_IMAGE_USES})")

    title = plan.get("title", "")
    low = title.lower()
    if len(title) > MAX_TITLE:
        err("titre", f"titre de {len(title)} caractères (maximum {MAX_TITLE})")
    if _has_emoji(title) or "#" in title:
        err("titre", "pas d'emoji ni de hashtag dans le titre")
    banned = [w.strip() for w in BANNED_TITLE if w in low]
    if banned:
        err("titre", f"mot interdit dans le titre : « {banned[0]} » (paradoxe affirmé, pas de mystère promis)")
    if title and opens_on_date(title):
        err("titre", "le titre commence par une date : commence par l'élément connu ou le paradoxe")

    header, end = plan.get("header", ""), plan.get("end_title", "")
    if header and end and header.upper().startswith(end.upper()) and not plan.get("famous"):
        warnings.append(f"[bandeau] le bandeau « {header} » répète le nom de l'affaire : si ce nom n'est pas connu "
                        "de tous, mets plutôt l'accroche ou la série (« 15 MIN AVANT L'ARMISTICE · 1918 »)")

    for k, s in enumerate(shots):
        keys = s.get("keys") or []
        relief = s.get("fx", {}).get("depth", 1.0 if k == 0 else 0.0)
        if s.get("image") and relief and len(keys) > 1:
            hs = [float(x[3]) for x in keys]
            if max(hs) - min(hs) > 0.12:
                err("relief", f"plan {k} ({s.get('image')}) en relief : le cadrage zoome de {max(hs):g} à {min(hs):g}, "
                              "ce zoom écrase le relief ; garde h presque fixe (écart ≤ 0,1) ou mets \"depth\": 0")
            if k > 0 and min(hs) < RELIEF_MIN_H:
                err("relief_cadrage", f"plan {k} ({s.get('image')}) en relief cadré trop serré (h = {min(hs):g} < "
                                      f"{RELIEF_MIN_H}) : le fond ne se voit pas, le relief passe pour un panoramique ; "
                                      "élargis (h de 0,95 à 0,88 par exemple) ou mets \"depth\": 0 pour un gros plan")

    img_shots = [s for s in shots if s.get("image")]
    if len(img_shots) > 1 and img_shots[-1]["image"] != img_shots[0]["image"]:
        warnings.append("[boucle] la dernière archive n'est pas celle du début : une fin qui renvoie à la 1re image "
                        "donne envie de revoir")
    return errors, warnings
