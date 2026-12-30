"""Style « documentaire » des épisodes longs (25/12/2026, choix du créateur sur l'extrait test Lumumba).

Seulement des archives, en noir et blanc homogène, plans lents, vrais silences, voix grave et posée (Gemini Charon),
une musique instrumentale discrète de la région de l'histoire (27/12/2026, demande du créateur), sans bruitage ni habillage : pas de carton de date, de plaque bleue, de carton citation, de carte systématique ; une
petite légende fine quand il faut situer le document. Les Shorts et les épisodes longs d'avant ne changent pas.

Depuis le 30/12/2026 (demande du créateur après l'étude d'AllThingsAfro) : images **variées** (`varie`, `controler_varie`) :
plaques, citations, mots-clés, cartes animées et reconstitutions signalées, et jamais plus de 4 plans de même nature de suite.

`appliquer` complète le plan au chargement (rendu et voix) ; `controler` ajoute les règles (lint.py).
"""
from __future__ import annotations

import re
import statistics

SINCE = "2026-12-25"              # épisodes longs datés de ce jour ou après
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
RECIT_SINCE = "2026-12-28"        # question unique, scènes, voix, doute (demande du créateur, 27/12/2026)
SCENES, VOIX_MIN, CAMPS_MIN = (4, 6), 3, 2
MODES_AUTO = ("mineur", "sauta")  # une couleur par grand moment, à tour de rôle
INTERDITS = {"card": "carton de texte ou de date", "sign": "plaque de rue", "citation": "carton citation",
             "journal": "page de journal fabriquée", "split": "écran partagé", "fog": "fond de brume",
             "reconstitution": "image générée"}

VARIE_SINCE = "2026-12-30"        # images variées (demande du créateur, 29/12/2026)
NATURES = ("portrait", "photo", "document", "objet", "lieu", "gravure")      # clé "nature" des plans image
PREUVES = ("objet", "document", "film", "table", "preuves")                  # nature du 1er plan (table, preuves : scenes.py)
SUITE_MAX = 4                     # plans de même nature à la suite
PLAQUES_MIN, PLAQUE_S, PLAQUE_MAX = 4, (2.5, 7.0), 40
ECRITS = (3, 12)                  # plans « citation » et « mots » dans l'épisode
CARTES_MAX = 4
MOT_MAX = 24
ADVERSAIRE_MOTS = 110             # ~la première minute


def varie(plan: dict, date: str | None = None) -> bool:
    return bool(plan.get("varie")) or bool(date) and date >= VARIE_SINCE


def concerne(plan: dict, date: str | None = None) -> bool:
    """Épisode long en style documentaire : dit par le plan (`"style"`), sinon par la date du dossier."""
    if plan.get("format") != "long" or plan.get("extrait_de"):
        return False
    if plan.get("style"):
        return plan["style"] == "documentaire"
    return bool(date) and date >= SINCE


def musique(plan: dict) -> dict | bool:
    """La musique de l'épisode : instruments de la région de l'histoire (palettes.py), douce, aux moments forts.

    `music.region` l'impose, sinon elle est devinée d'après le texte. Sans `sections`, le moteur les place seul :
    l'ouverture, chaque `repere` (nouvelle partie), la fin. Ni impacts ni montées (`hits`, `rise`, `pulse`) dans ce style ;
    elle se tait sous les vraies voix d'archives (score.compose). `"music": false` : épisode sans musique."""
    from .palettes import infer_region
    m = plan.get("music")
    if m is False:
        return False
    m = m or {}
    out = {"region": m.get("region") or infer_region(plan), "sections": m.get("sections") or sections_auto(plan)}
    return {**out, **{k: m[k] for k in ("tonique", "drone") if m.get(k)}}


def sections_auto(plan: dict) -> list[list]:
    """Ouverture, début de chaque partie (`repere`), fin ; deux passages qui se touchent n'en font qu'un."""
    lines = plan.get("lines", [])
    n = len(lines)
    if n < 8:
        return [[0, "fin", "mineur", 4.8, 1]] if n else []
    starts = [i for i, ln in enumerate(lines) if str(ln.get("repere") or "").strip() and 3 < i < n - 3]
    spans = [[0, 3]] + [[i - 1, i + 2] for i in starts] + [[n - 3, n - 1]]
    merged = [spans[0]]
    for a, b in spans[1:]:
        if a <= merged[-1][1] + 1:
            merged[-1][1] = max(b, merged[-1][1])
        else:
            merged.append([a, b])
    out = []
    for k, (a, b) in enumerate(merged):
        last = k == len(merged) - 1
        # fin d'une partie : la musique entre dans le silence qui suit la phrase, avant le passage au noir
        out.append([0 if a == 0 else f"L{a}.end", "fin" if last else f"L{b}.end",
                    "sauta" if last else MODES_AUTO[k % 2] if k else "mineur", (4.8, 4.4, 5.0)[k % 3], 1])
    return out


def appliquer(plan: dict, date: str | None = None) -> dict:
    """Le plan complété : voix, image, silence. Bruitages, tampons et carton final du plan sont ignorés ;
    la musique est celle de la région (`musique`)."""
    if not concerne(plan, date):
        return plan
    v = plan.get("voice") or {}
    own = str(v.get("style") or "").replace(STYLE_VOIX, "").strip()
    voice = {**v, "name": VOIX, "style": f"{STYLE_VOIX} {own}".strip(), "pause": max(PAUSE, float(v.get("pause", PAUSE)))}
    voice.pop("rythme", None)
    paroles = {k: {**e, "interprete": INTERPRETE if e.get("interprete") in (None, VOIX) else e["interprete"]}
               for k, e in (plan.get("paroles") or {}).items()}
    out = {**plan, "style": "documentaire", "grade": "documentaire", "voice": voice, "end_title": "", "end_sub": [],
           "end_card_seconds": FIN, "music": musique(plan), "bruitages": [], "stamps": [], "flash": [], "hook": [], "header": ""}
    if paroles:
        out["paroles"] = paroles
    if varie(plan, date):
        out["varie"] = True
    else:
        out.pop("plaques", None)
    return out


def _mots(t) -> list[str]:
    return re.findall(r"\w+", str(t or "").lower())


def controler_recit(plan: dict, err) -> None:
    """`"recit"` : l'épisode répond à UNE question, par des scènes, avec plusieurs voix, et dit ce qu'on ne sait pas.

    Les numéros de `ligne` sont ceux de `"lines"` (paroles d'archives comprises, à partir de 0). docs/frontieres.md, section 12."""
    r = plan.get("recit")
    lines = plan.get("lines", [])
    if not isinstance(r, dict):
        err("recit", "\"recit\" absent : question, point_de_vue, parties, scenes, voix, doute (docs/frontieres.md, section 12)")
        return

    def ligne(e) -> int | None:
        n = e.get("ligne") if isinstance(e, dict) else None
        return n if isinstance(n, int) and not isinstance(n, bool) and 0 <= n < len(lines) else None

    q = str(r.get("question") or "").strip()
    debut = " ".join(_mots(" ".join(ln.get("text", "") for ln in lines[:12] if not ln.get("parole"))))
    if not q.endswith("?") or not 4 <= len(_mots(q)) <= 25:
        err("recit", "\"question\" : une seule question, courte (25 mots au plus), qui finit par « ? »")
    elif " ".join(_mots(q)) not in debut:
        err("recit", f"la question « {q} » n'est pas dite, mot pour mot, dans l'ouverture (12 premières phrases)")
    if len(_mots(r.get("point_de_vue"))) < 8:
        err("recit", "\"point_de_vue\" : une phrase qui dit depuis qui on raconte et ce que l'épisode veut montrer")
    reperes = [str(ln["repere"]).strip() for ln in lines if str(ln.get("repere") or "").strip()]
    dites = {str(p.get("repere", "")).strip() for p in r.get("parties") or [] if len(_mots(p.get("repond"))) >= 5}
    perdues = [x for x in reperes if x not in dites]
    if perdues:
        err("recit", f"\"parties\" : dis en quoi « {perdues[0]} » répond à la question (\"repere\", \"repond\") ; une partie qui "
                     "n'y répond pas se supprime")

    scenes = r.get("scenes") or []
    if not SCENES[0] <= len(scenes) <= SCENES[1]:
        err("scenes", f"{len(scenes)} scène(s) : il en faut {SCENES[0]} à {SCENES[1]}, des moments précis plutôt qu'un résumé")
    nums = [ligne(s) for s in scenes]
    if any(n is None for n in nums) or any(not str(s.get(k) or "").strip() for s in scenes if isinstance(s, dict)
                                           for k in ("ou", "qui", "decision")):
        err("scenes", "chaque scène dit sa \"ligne\", \"ou\" (lieu et date), \"qui\" et \"decision\" (ce qui se joue)")
    elif nums and (nums != sorted(set(nums)) or nums[0] > 2):
        err("scenes", "les scènes sont dans l'ordre des lignes, et la première ouvre l'épisode (ligne 0 à 2)")

    voix = [v for v in r.get("voix") or [] if isinstance(v, dict)]
    for v in voix:
        n = ligne(v)
        if n is None or not str(v.get("qui") or "").strip() or not str(v.get("camp") or "").strip():
            err("temoins", f"voix « {v.get('qui', '?')} » : \"ligne\", \"qui\" et \"camp\" (d'où il parle) obligatoires")
        elif not lines[n].get("parole") and (not str(v.get("source") or "").strip() or "«" not in lines[n].get("text", "")):
            err("temoins", f"voix « {v['qui']} », ligne {n} : le narrateur lit ses mots exacts entre « », avec leur \"source\"")
    if len({" ".join(_mots(v.get("qui"))) for v in voix}) < VOIX_MIN or len({" ".join(_mots(v.get("camp"))) for v in voix}) < CAMPS_MIN:
        err("temoins", f"\"voix\" : au moins {VOIX_MIN} personnes de {CAMPS_MIN} camps (enregistrement libre d'abord, sinon lettre, "
                       "journal, mémoires ou historien cités mot pour mot par le narrateur)")
    if sum(bool(ln.get("parole")) for ln in lines) < 2 and not plan.get("note_voix_archives"):
        err("temoins", "moins de 2 vrais enregistrements : écris dans \"note_voix_archives\" ce que tu as cherché et écouté")

    doutes = r.get("doute") or []
    doutes = [doutes] if isinstance(doutes, dict) else doutes
    if not any(ligne(d) is not None and str(d.get("source") or "").strip() for d in doutes):
        err("doute", "\"doute\" : la ligne où l'épisode dit ce qu'on ne sait pas ou ce que les historiens discutent, avec la source")


def controler_adversaire(plan: dict, err) -> None:
    """Une voix de `recit.voix` marquée `"adversaire": true` s'entend dans la première minute."""
    lines = plan.get("lines", [])
    mots = lambda n: sum(len(_mots(ln.get("text"))) for ln in lines[:n])      # noqa: E731
    ok = [v for v in (plan.get("recit") or {}).get("voix") or [] if isinstance(v, dict) and v.get("adversaire")
          and isinstance(v.get("ligne"), int) and mots(v["ligne"]) <= ADVERSAIRE_MOTS]
    if not ok:
        err("adversaire", "une des \"voix\" porte \"adversaire\": true et parle dans la première minute (avant le "
                          f"{ADVERSAIRE_MOTS}e mot) : ses mots exacts, sourcés, face au personnage")


def nature(s: dict) -> str:
    k = s.get("type", "image")
    return str(s.get("nature") or "") if k == "image" else k


def controler_varie(plan: dict, shots: list[dict], err) -> None:
    """Images variées : nature de chaque plan, plaques, citations et mots-clés, cartes sourcées, preuve en ouverture."""
    sans = [k for k, s in enumerate(shots) if s.get("type", "image") == "image" and s.get("nature") not in NATURES]
    if sans:
        err("nature", f"plans {', '.join(map(str, sans[:12]))} : \"nature\" manquante ({', '.join(NATURES)})")
    if nature(shots[0]) not in PREUVES:
        err("preuve", "le 1er plan montre un objet, un document ou un film de la scène (la preuve), pas "
                      f"« {nature(shots[0]) or '?'} »")
    suite, avant = 0, None
    for k, s in enumerate(shots):
        n = nature(s)
        if n == "noir":
            continue
        suite = suite + 1 if n == avant else 1
        avant = n
        if n and suite == SUITE_MAX + 1:
            err("variete", f"plans {k - SUITE_MAX} à {k} : plus de {SUITE_MAX} « {n} » de suite ; change de nature d'image "
                           "(film, portrait, document, carte, objet, citation, mots)")
    plaques = plan.get("plaques") or []
    if len(plaques) < PLAQUES_MIN:
        err("plaque", f"{len(plaques)} plaque(s) : au moins {PLAQUES_MIN} (\"plaques\" : date, lieu ou nom, à chaque "
                      "nouvelle scène et à chaque nouveau personnage)")
    for p in plaques:
        if not str(p.get("text") or "").strip() or len(str(p["text"])) > PLAQUE_MAX or len(str(p.get("sub", ""))) > LEGENDE_MAX:
            err("plaque", f"plaque « {str(p.get('text'))[:40]} » : {PLAQUE_MAX} signes au plus, \"sub\" {LEGENDE_MAX} au plus")
    for k, s in enumerate(shots):
        if s.get("type") == "mots":
            ms = s.get("mots") or []
            if not 1 <= len(ms) <= 3 or not s.get("background") or any(
                    not isinstance(m, dict) or not 0 < len(str(m.get("text", ""))) <= MOT_MAX for m in ms):
                err("mots", f"plan {k} : \"background\" (une archive) et 1 à 3 \"mots\" de {MOT_MAX} signes au plus")
            elif any(re.search(r"\d", str(m["text"])) for m in ms) and not str(s.get("source") or "").strip():
                err("mots", f"plan {k} : un chiffre à l'écran porte sa \"source\"")
    n = sum(s.get("type") in ("citation", "mots") for s in shots)
    if not ECRITS[0] <= n <= ECRITS[1]:
        err("ecrits", f"{n} plan(s) « citation » ou « mots » : de {ECRITS[0]} à {ECRITS[1]}, pour les phrases et les chiffres forts")


def controler_plaques(plan: dict, shots: list[dict], tl, err) -> None:
    """Durée et place des plaques, une fois la voix lue : jamais sur un plan déjà écrit, une légende ou une vraie voix."""
    pris = [(s["t0"], s["t1"], f"le plan « {s['type']} »") for s in shots 
            if s.get("type") in ("citation", "mots", "map", "noir", "table", "preuves")]
    pris += [(tl.t(x["from"]), tl.t(x["to"]), f"la légende « {x['text']} »") for x in plan.get("labels", [])]
    pris += [(a, b, "une vraie voix sous-titrée") for a, b, *_ in getattr(tl, "paroles", [])]
    for p in plan.get("plaques") or []:
        a, b = tl.t(p["from"]), tl.t(p["to"])
        if not PLAQUE_S[0] <= b - a <= PLAQUE_S[1]:
            err("plaque", f"plaque « {p['text']} » : {b - a:.1f} s à l'écran ({PLAQUE_S[0]:g} à {PLAQUE_S[1]:g} s)")
        for x, y, quoi in pris:
            if min(b, y) - max(a, x) > 0.5:
                err("plaque", f"plaque « {p['text']} » ({a:.0f} s) par-dessus {quoi}")
        pris.append((a, b, f"la plaque « {p['text']} »"))


def controler(plan: dict, shots: list[dict], err, warnings: list[str], date: str | None = None) -> None:
    lines = plan.get("lines", [])
    if date and date >= RECIT_SINCE:
        controler_recit(plan, err)
    libre = varie(plan, date)
    if libre:
        controler_adversaire(plan, err)
        if shots:
            controler_varie(plan, shots, err)
    if not any(ln.get("parole") for ln in lines) and not plan.get("note_voix_archives"):
        err("voix", "aucune vraie voix : cherche et écoute (paroles.py : carnet, sources --paroles, ecouter) ; si rien n'est "
                    "libre, écris ce que tu as écouté dans \"note_voix_archives\"")
    from .palettes import PALETTES
    m = plan.get("music") or {}
    if m.get("region") and m["region"] not in PALETTES:
        err("musique", f"région « {m['region']} » inconnue : {', '.join(PALETTES)}")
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
        if what and not (libre and s.get("type") in ("citation", "reconstitution")):
            err("sobriete", f"plan {k} : {what} : la voix dit la date ou la citation, l'écran garde une archive (ou un "
                            "court passage au noir, \"type\": \"noir\")")
        if (s.get("fx", {}).get("atmo") and not (libre and s.get("type") == "reconstitution")) or s.get("fx", {}).get("shake"):
            err("sobriete", f"plan {k} : effet ajouté sur l'archive : le document reste tel quel")
    maps = [s for s in shots if s.get("type") == "map"]
    if len(maps) > (CARTES_MAX if libre else 1) or any(not str(s.get("pourquoi", "")).strip() for s in maps):
        err("carte", f"{len(maps)} carte(s) : " + (f"{CARTES_MAX} au plus, quand un territoire est en jeu, avec " if libre
                     else "aucune par défaut ; une seule si le récit est incompréhensible sans elle, avec ") +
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
