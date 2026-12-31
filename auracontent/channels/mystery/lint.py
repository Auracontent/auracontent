"""Règles éditoriales d'un short d'archives, vérifiées avant la planche (`cli <épisode> stills`).

Elles viennent des chiffres de la chaîne (YouTube Studio, novembre 2026) et des chaînes d'histoire qui font des
centaines de milliers de vues (docs/mystery.md, sections 3, 6 et 10) :
- ouvrir sur une date fait partir les gens (« 11 novembre 1918, 10 h 45 » : 60,6 % ont continué ; le paradoxe
  « La France a fêté une victoire qui n'a jamais existé » : 72,8 %) ;
- la première image doit se comprendre sans le son : un sujet en gros plan, pas un paysage lointain ;
- la carte n'est plus imposée (22/12/2026) : la même carte de France qui zoome dans chaque vidéo faisait « tout
  automatique » ; elle vient quand le récit a besoin du lieu, jamais dans les 3 premières secondes (c'est l'accroche),
  et pas plus de 2 épisodes de suite ;
- une même archive pas plus de deux fois ;
- titre sans « secret », sans emoji ni hashtag (YouTube : 36 % pour « Découvrez le secret… ») ;
- un plan en relief garde un cadrage presque fixe : un fort zoom écrase le relief (Colonne Vendôme, 2/12) ;
- un plan en relief (hors 1er plan) est cadré large (`h` ≥ 0,85) : le fond doit se voir autour du sujet, sinon le
  glissement du premier plan passe pour un simple panoramique (maréchal Ney, 5/12 : visage plein cadre à h = 0,65).

- pas de tic d'écriture : « Sauf que… » revenait dans 16 épisodes sur 19 (12 fois en phrase seule) et faisait sonner
  chaque vidéo comme le même script écrit par une IA. Les formules de retournement toutes faites sont refusées, et une
  phrase courte (4 mots au plus) déjà dite dans 2 des 8 épisodes précédents aussi : le retournement passe par les faits.

- court et bouclé (épisodes à partir du 12/12/2026) : la Joconde (11/12, 49 s, 1 100 vues) n'était regardée que
  12 s en moyenne et 47 % balayaient tout de suite ; YouTube a cessé de la proposer au bout de 12 h. La voix fait
  90 à 115 mots (30 à 40 s), et la dernière archive est celle du début (la fin renvoie à la 1re image : on revoit).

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
MAP_NOT_BEFORE = 3.0      # secondes : les premières sont à l'accroche (le sujet, pas une carte)
MAP_STREAK = 2            # une carte dans les 2 épisodes précédents : pas de 3e de suite
FIRST_SHOT_MAX_H = 0.65   # part de l'image visible au premier instant (1 = image entière)
MAX_IMAGE_USES = 2
RELIEF_MIN_H = 0.85      # plan en relief : cadrage assez large pour voir le fond (sauf le 1er plan)
MAX_TITLE = 70
WORDS_MIN, WORDS_MAX = 85, 115   # mots prononcés (`say` s'il existe) : 30 à 40 s avec Orus
BANNED_TITLE = ("secret", "découvrez", "decouvrez", "mystère", "mystere", "caché", "cache ", "dévoil", "devoil",
                "incroyable", "hallucinant")


# Formules de transition toutes faites, refusées en début de phrase (le spectateur les entend venir d'une vidéo à l'autre).
TICS = ("sauf que", "et pourtant", "mais ce n'est pas tout", "mais attendez", "accrochez-vous", "spoiler",
        "vous ne devinerez jamais", "personne ne s'attendait", "le plus fou", "et c'est là que", "mais voilà",
        "plot twist", "le problème", "seul problème")
TIC_HISTORY = 8          # épisodes précédents comparés
TIC_REPEAT = 2           # une phrase courte déjà dite dans 2 d'entre eux = un tic de la chaîne
SHORT_LINE = 4           # mots


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9']+", t))


def tics(plan: dict, history: list[dict]) -> list[str]:
    """Tics d'écriture : formules toutes faites, et phrases courtes qui reviennent d'un épisode à l'autre."""
    out = []
    bad = [_norm(x) for x in TICS]
    for i, ln in enumerate(plan.get("lines", [])):
        n = _norm(ln.get("text", ""))
        hit = next((b for b, raw in zip(bad, TICS) if n == b or n.startswith(b + " ")), None)
        if hit:
            raw = TICS[bad.index(hit)]
            out.append(f"phrase {i} (« {ln['text'][:45]} ») : « {raw} » est une formule toute faite ; dis le "
                       "retournement par le fait lui-même (une date, un chiffre, un nom, une action), sans connecteur")
    seen = Counter()
    for h in history[-TIC_HISTORY:]:
        seen.update({_norm(x.get("text", "")) for x in h.get("lines", [])
                     if 0 < len(_norm(x.get("text", "")).split()) <= SHORT_LINE})
    for i, ln in enumerate(plan.get("lines", [])):
        n = _norm(ln.get("text", ""))
        if 0 < len(n.split()) <= SHORT_LINE and seen[n] >= TIC_REPEAT:
            out.append(f"phrase {i} (« {ln['text']} ») déjà dite dans {seen[n]} des {min(len(history), TIC_HISTORY)} "
                       "derniers épisodes : c'est devenu un tic de la chaîne, écris une autre phrase")
    return out


# Série « 101 départements, 101 histoires » (validée par le créateur le 29/12/2026) : docs/mystery.md, section 1 bis
SERIE_SINCE = "2026-12-29"
SUITE_SINCE = "2026-12-30"        # carton et dernière image du prochain épisode (Compiègne finissait encore sur le wagon)
DEPARTEMENTS = ({f"{n:02d}" for n in range(1, 96) if n != 20} | {"2A", "2B", "971", "972", "973", "974", "976"})
ACCROCHE_MOTS = 8                 # 1re phrase, jusqu'au premier point
RETOURNEMENT = (0.50, 0.92)       # part des mots dits avant le retournement


def _mots(text: str) -> int:
    return len(re.findall(r"[\wÀ-ÿ'’-]+", text))  # noqa: RUF001


def serie(plan: dict, shots: list[dict], history: list[dict], err, date: str = "") -> None:
    """Un département, une accroche courte, un retournement tardif, et la promesse de l'épisode suivant, tenue."""
    dep, suiv = plan.get("departement") or {}, plan.get("suivant") or {}
    lines = plan.get("lines", [])
    if dep.get("code") not in DEPARTEMENTS or not dep.get("nom"):
        err("serie", "\"departement\": {\"code\": \"60\", \"nom\": \"Oise\"} manque ou est faux (docs/mystery.md, section 1 bis)")
        return
    faits = [h for h in history if (h.get("departement") or {}).get("code")]
    if dep["code"] in {h["departement"]["code"] for h in faits}:
        err("serie", f"le département {dep['code']} a déjà son épisode")
    promis = (faits[-1].get("suivant") or {}).get("code") if faits else None
    if promis and promis != dep["code"]:
        err("promesse", f"l'épisode précédent a promis le {promis} : tiens la promesse")
    if dep["code"] not in str(plan.get("header", "")):
        err("serie", f"le bandeau (\"header\") porte le département : « {dep['nom'].upper()} · {dep['code']} »")
    if not lines:
        return
    premiere = re.split(r"(?<=[.!?…])\s", lines[0].get("text", "").strip())[0]
    if _mots(premiere) > ACCROCHE_MOTS:
        err("accroche", f"accroche de {_mots(premiere)} mots (maximum {ACCROCHE_MOTS}) : « {premiere} »")
    n = plan.get("retournement")
    if not isinstance(n, int) or isinstance(n, bool) or not 0 < n < len(lines) - 1:
        err("retournement", "\"retournement\" : le numéro de la phrase (à partir de 0) qui change ce qu'on croyait")
    else:
        total = sum(_mots(x.get("text", "")) for x in lines[:-1]) or 1
        part = sum(_mots(x.get("text", "")) for x in lines[:n]) / total
        if not RETOURNEMENT[0] <= part <= RETOURNEMENT[1]:
            err("retournement", f"il arrive à {part:.0%} du récit : place-le entre {RETOURNEMENT[0]:.0%} et {RETOURNEMENT[1]:.0%}")
    accroche = _norm(str(suiv.get("accroche", "")))
    if suiv.get("code") not in DEPARTEMENTS or suiv.get("code") == dep["code"] or not accroche:
        err("promesse", "\"suivant\": {\"code\": \"75\", \"accroche\": \"l'homme qui a vendu la tour Eiffel\"} manque")
    elif accroche not in _norm(lines[-1].get("text", "")):
        err("promesse", "la dernière phrase annonce l'épisode suivant avec son accroche, mot pour mot")
    if shots and not any(s.get("aujourdhui") for s in shots[len(shots) // 2:]):
        err("aujourdhui", "un plan de la 2e moitié montre le lieu aujourd'hui (\"aujourdhui\": true) : c'est la signature de la série")
    if date >= SUITE_SINCE:
        nom = str(suiv.get("nom", "")).strip()
        if not nom:
            err("promesse", "\"suivant\" : ajoute \"nom\", le lieu affiché sur le carton de fin (« Paris »)")
        elif _norm(nom) not in _norm(lines[-1].get("text", "")):
            err("promesse", f"la dernière phrase dit aussi le lieu du prochain épisode (« {nom} »)")
        if shots and (not shots[-1].get("prochain") or shots[-1].get("image") in {s.get("image") for s in shots[:-1]}):
            err("prochain", "le dernier plan montre le lieu ou le personnage du PROCHAIN épisode (\"prochain\": true), avec une image "
                            "pas encore vue : c'est ce que dit la voix à ce moment-là")


def _has_emoji(text: str) -> bool:
    return any(unicodedata.category(c) in ("So", "Sk", "Cs") or 0x1F000 <= ord(c) <= 0x1FFFF for c in text)


def opens_on_date(text: str) -> bool:
    """La phrase commence-t-elle par une date (jour, mois ou année) dans ses premiers mots ?"""
    head = " ".join(text.split()[:6])
    return bool(DATE_OPENING.match(head))


def check(plan: dict, shots: list[dict], history: list[dict] | None = None,
          date: str = "") -> tuple[list[str], list[str]]:
    """(erreurs, avertissements) pour un plan dont les plans `shots` ont leurs temps `t0`/`t1` résolus.

    `history` : les plans des épisodes précédents (du plus ancien au plus récent) ; None = pas de contrôle des tics
    (anciens épisodes rendus à nouveau). `date` : celle du dossier (AAAA-MM-JJ), pour les règles de la série."""
    errors, warnings = [], []
    ok = plan.get("lint_ok", {}) or {}

    def err(rule: str, msg: str) -> None:
        (warnings if rule in ok else errors).append(f"[{rule}] {msg}" + (f" (exception : {ok[rule]})" if rule in ok else ""))

    if history is not None:
        for m in tics(plan, history):
            err("tic", m)
    if history is not None and re.match(r"\d{4}-\d{2}-\d{2}$", date) and date >= SERIE_SINCE:
        serie(plan, shots, history, err, date)
    # miniature (23/12/2026) : portrait en buste + phrase-choc, épisodes datés du 24/12/2026 ou après
    if str(plan.get("slug", ""))[:10] >= "2026-12-24":
        mi = plan.get("miniature") or {}
        tx = [str(x) for x in (mi.get("texte") or [])]
        if not (2 <= len(tx) <= 3):
            err("miniature", "\"miniature\": {\"texte\": 2 ou 3 lignes de phrase-choc (« IL A FAIT », « *RASER* LA », "
                             "« PRISON DU ROI »), \"image\": un portrait en buste} manque (docs/mystery.md, section 7)")
        else:
            if sum(t.count("*") for t in tx) != 2:
                err("miniature", "un seul mot en jaune dans la miniature, entre deux étoiles (*RASER*)")
            if any(len(t.replace("*", "")) > 16 for t in tx):
                err("miniature", "une ligne de miniature fait plus de 16 caractères : elle serait trop petite")
            if mi.get("image") not in (plan.get("images") or {}):
                err("miniature", f"l'image de la miniature ({mi.get('image')}) n'est pas dans \"images\"")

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
        if maps and maps[0]["t0"] < MAP_NOT_BEFORE:
            err("map", f"carte à {maps[0]['t0']:.1f} s : les {MAP_NOT_BEFORE:g} premières secondes montrent le sujet "
                       "(visage, objet, monument), la carte vient quand le récit dit le lieu")
        recent = [any(s.get("type") == "map" for s in h.get("shots", [])) for h in (history or [])[-MAP_STREAK:]]
        if maps and len(recent) == MAP_STREAK and all(recent):
            err("map", f"une carte dans chacun des {MAP_STREAK} épisodes précédents : situe le lieu autrement cette "
                       "fois (label, panneau, plaque de rue, vue du monument, une de journal) ; la même carte à "
                       "chaque vidéo donne l'impression d'une chaîne automatique")

    uses = Counter(s.get("image") for s in shots if s.get("image"))
    for key, n in uses.items():
        if n > MAX_IMAGE_USES and plan.get("style") != "enquete":       # enquete.verifier compte ses pièces lui-même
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

    new = history is not None                     # règles du 12/12/2026 : nouveaux épisodes seulement
    if new:
        n_words = sum(len(re.findall(r"[\wÀ-ÿ'’-]+", ln.get("say") or ln.get("text", ""))) for ln in lines)  # noqa: RUF001
        if n_words > WORDS_MAX:
            err("longueur", f"voix de {n_words} mots (maximum {WORDS_MAX}, 30 à 40 s) : la Joconde était regardée "
                            "12 s sur 49 ; coupe ce qui plante le décor, garde une info nouvelle toutes les 2 à 3 s")
        elif n_words < WORDS_MIN:
            warnings.append(f"[longueur] voix de {n_words} mots seulement (visé : {WORDS_MIN} à {WORDS_MAX})")
    img_shots = [s for s in shots if s.get("image")]
    if plan.get("style") == "enquete":
        if history and history[-1].get("style") == "enquete":
            err("style", "l'épisode précédent est déjà une enquête : prends le style habituel, deux de suite lassent")
    elif not plan.get("departement") and len(img_shots) > 1 and img_shots[-1]["image"] != img_shots[0]["image"]:
        msg = ("la dernière archive n'est pas celle du début : une fin qui renvoie à la 1re image donne envie de "
               "revoir (les revisionnages comptent énormément pour un Short)")
        if new:
            err("boucle", msg)
        else:
            warnings.append(f"[boucle] {msg}")
    return errors, warnings


TEXT_RULES = ("tic", "date", "longueur", "titre", "miniature", "serie", "accroche", "retournement", "promesse")


def text_errors(plan: dict, history: list[dict] | None = None, date: str = "") -> list[str]:
    """Règles qui ne dépendent que du texte : vérifiées AVANT la voix, pour ne pas dépenser le quota Gemini sur une
    voix que la planche refusera ensuite (Abomey, 12/12 : 119 mots refusés après génération, quota épuisé)."""
    errors, _ = check(plan, [], history, date)
    return [e for e in errors if e.startswith(tuple(f"[{r}]" for r in TEXT_RULES))]
