"""Style « documentaire » des épisodes longs (25/12/2026, choix du créateur sur l'extrait test Lumumba).

Seulement des archives, en noir et blanc homogène, plans lents, vrais silences, voix grave et posée (Gemini Charon),
sans musique ni habillage : pas de carton de date, de plaque bleue, de carton citation, de carte systématique ; une
petite légende fine quand il faut situer le document. Les Shorts et les épisodes longs d'avant ne changent pas.

`appliquer` complète le plan au chargement (rendu et voix) ; `controler` ajoute les règles (lint.py).
"""
from __future__ import annotations

import statistics

SINCE = "2026-12-26"              # épisodes longs datés de ce jour ou après
VOIX = "Charon"
INTERPRETE = "Orus"               # Charon est le narrateur : l'interprète des voix étrangères en change
STYLE_VOIX = ("French history documentary narrator for a cultural television channel. Very deep, low, warm chest voice, "
              "close to the microphone. Slow and composed, sober, never theatrical, never advertising. Lets each sentence "
              "land. Falling intonation at the end of sentences.")
PAUSE = 1.0                       # silence par défaut entre deux phrases (secondes)
FIN = 3.0                         # fondu au noir final, sans carton
FONDU, NOIR = 0.9, 1.8            # enchaîné entre deux archives ; passage par le noir entre deux parties
MOTS_MIN = 1500                   # ~14 min à ce rythme (~110 mots par minute, silences compris)
MOTS_PAR_ARCHIVE = 22             # une archive différente pour ~12 s
PLAN_MIN, PLAN_MEDIAN = 4.0, 5.5  # secondes, archives fixes
LEGENDE_MAX = 60
INTERDITS = {"card": "carton de texte ou de date", "sign": "plaque de rue", "citation": "carton citation",
             "journal": "page de journal fabriquée", "split": "écran partagé", "fog": "fond de brume",
             "reconstitution": "image générée"}


def concerne(plan: dict, date: str | None = None) -> bool:
    """Épisode long en style documentaire : dit par le plan (`"style"`), sinon par la date du dossier."""
    if plan.get("format") != "long" or plan.get("extrait_de"):
        return False
    if plan.get("style"):
        return plan["style"] == "documentaire"
    return bool(date) and date >= SINCE


def appliquer(plan: dict, date: str | None = None) -> dict:
    """Le plan complété : voix, image, silence. Musique, bruitages, tampons et carton final du plan sont ignorés."""
    if not concerne(plan, date):
        return plan
    v = plan.get("voice") or {}
    own = str(v.get("style") or "").replace(STYLE_VOIX, "").strip()
    voice = {**v, "name": VOIX, "style": f"{STYLE_VOIX} {own}".strip(), "pause": max(PAUSE, float(v.get("pause", PAUSE)))}
    voice.pop("rythme", None)
    paroles = {k: {**e, "interprete": INTERPRETE if e.get("interprete") in (None, VOIX) else e["interprete"]}
               for k, e in (plan.get("paroles") or {}).items()}
    out = {**plan, "style": "documentaire", "grade": "documentaire", "voice": voice, "end_title": "", "end_sub": [],
           "end_card_seconds": FIN, "music": {}, "bruitages": [], "stamps": [], "flash": [], "hook": [], "header": ""}
    if paroles:
        out["paroles"] = paroles
    return out


def controler(plan: dict, shots: list[dict], err, warnings: list[str]) -> None:
    lines = plan.get("lines", [])
    if not any(ln.get("parole") for ln in lines) and not plan.get("note_voix_archives"):
        err("voix", "aucune vraie voix : cherche et écoute (paroles.py : carnet, sources --paroles, ecouter) ; si rien n'est "
                    "libre, écris ce que tu as écouté dans \"note_voix_archives\"")
    for lb in plan.get("labels", []):
        tx = str(lb.get("text", ""))
        if tx.isupper() or len(tx) > LEGENDE_MAX:
            err("legende", f"légende « {tx[:40]} » : minuscules, courte ({LEGENDE_MAX} signes au plus), « Léopoldville, "
                           "juillet 1960 »")
    for key, e in (plan.get("paroles") or {}).items():
        if str(e.get("qui", "")).isupper() or str(e.get("titre", "")).isupper():
            err("legende", f"parole {key} : « qui » et « titre » en minuscules (« Thomas Sankara », « président de la "
                           "Haute-Volta »)")
    for k, s in enumerate(shots):
        what = INTERDITS.get(s.get("type", "image"))
        if what:
            err("sobriete", f"plan {k} : {what} : la voix dit la date ou la citation, l'écran garde une archive (ou un "
                            "court passage au noir, \"type\": \"noir\")")
        if s.get("fx", {}).get("atmo") or s.get("fx", {}).get("shake"):
            err("sobriete", f"plan {k} : effet ajouté sur l'archive : le document reste tel quel")
    maps = [s for s in shots if s.get("type") == "map"]
    if len(maps) > 1 or any(not str(s.get("pourquoi", "")).strip() for s in maps):
        err("carte", f"{len(maps)} carte(s) : aucune par défaut ; une seule si le récit est incompréhensible sans elle, avec "
                     "la raison dans \"pourquoi\"")
    still = [s["t1"] - s["t0"] for s in shots if s.get("type", "image") == "image" and "t0" in s]
    if still:
        short = sum(d < PLAN_MIN for d in still)
        if short > 0.1 * len(still) or statistics.median(still) < PLAN_MEDIAN:
            err("lenteur", f"{short} archive(s) de moins de {PLAN_MIN:g} s, durée médiane {statistics.median(still):.1f} s "
                           f"(minimum {PLAN_MEDIAN:g} s) : laisse le temps de regarder, 6 à 12 s par document")
    pauses = [float(ln.get("pause", 0)) for ln in lines]
    words = sum(len(ln.get("text", "").split()) for ln in lines)
    if words and sum(p >= 2.5 for p in pauses) < words / 400:
        warnings.append("[silence] peu de vrais silences : une pause de 2,5 à 6 s après les moments forts, sur une archive "
                        "ou un film qui continue (au moins une tous les ~400 mots)")
