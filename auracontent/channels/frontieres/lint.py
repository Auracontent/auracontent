"""Règles éditoriales d'un short d'archives, vérifiées avant la planche (`cli <épisode> stills`).

Elles viennent des chiffres de la chaîne (YouTube Studio, novembre 2026) et des chaînes d'histoire qui font des
centaines de milliers de vues (docs/frontieres.md, sections 3, 6 et 10) :
- ouvrir sur une date fait partir les gens (« 11 novembre 1918, 10 h 45 » : 60,6 % ont continué ; le paradoxe
  « La France a fêté une victoire qui n'a jamais existé » : 72,8 %) ;
- la première image doit se comprendre sans le son : un sujet en gros plan, pas un paysage lointain ;
- une carte dans les 4 premières secondes (Short) : le spectateur cherche si c'est près de chez lui ; en format long,
  la carte vient après l'accroche (15 s) et le 1er plan dure au moins 5 s (Béhanzin, 16/12 : 35 % restaient à 0:31) ;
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

import json

import re
import unicodedata
from collections import Counter
from pathlib import Path

from . import carte, documentaire, miniatures, scenes
from .timeline import SHORT_NET_SINCE

MONTHS = ("janvier", "février", "fevrier", "mars", "avril", "mai", "juin", "juillet", "août", "aout", "septembre",
          "octobre", "novembre", "décembre", "decembre")
# « Le 11 novembre 1918, … », « En 1420, … », « 1789. », « Au printemps 1940, … », « Dans les années 1930, … »
# « Abomey, novembre 1892. » : un lieu (1 à 3 mots, majuscule) suivi d'une virgule ne cache pas la date (Béhanzin, 16/12).
DATE_OPENING = re.compile(
    r"^\s*(?:[A-ZÀ-Ý][\w'’-]*(?:\s+[\w'’-]+){0,2},\s*)?"
    r"(?:(?:le|en|au|à|a|dans|vers|depuis|dès|des)\b[^,.:]{0,25}?)?(?:\d{1,2}(?:er)?\s+(?:" + "|".join(MONTHS)
    + r")\b|\b\d{3,4}\b|\b(?:" + "|".join(MONTHS) + r")\b)", re.IGNORECASE)
FIRST_SHOT_MAX_H = 0.65   # part de l'image visible au premier instant (1 = image entière)
MAX_IMAGE_USES = 2
RELIEF_MIN_H = 0.85      # plan en relief : cadrage assez large pour voir le fond (sauf le 1er plan)
MAX_TITLE = 70
WORDS_MIN = 85                   # mots prononcés (`say` s'il existe) : en dessous, un Short trop maigre (avertissement)
# 22/12/2026 : plus de durée imposée au Short, elle suit l'histoire ; seule borne, celle de YouTube (3 min pour un Short)
SHORT_WORDS_LIMIT = 420           # ~2 min 50 avec Orus, carton final compris : au-delà, YouTube n'en fait plus un Short
SHORT_MAX_SECONDS = 170.0         # durée réelle (voix lue + carton final), mesurée avant la planche : marge sous les 3 min
# Format long (`"format": "long"`, 8 à 20 min) : un récit continu, sans cartons de chapitre (12/12 : « comme La
# Folle Histoire ») ; autres bornes, pas de boucle, carte dans la 1re minute, musique aux moments forts seulement.
COLLECTIONS = ("Empires et royaumes", "Souverains", "Batailles et résistances", "Ce que disent les sources")
DEJA_VU_SINCE = "2026-12-20"   # épisodes longs datés de ce jour ou après : archives des épisodes longs précédents comptées
DEJA_VU_MAX = 0.15             # part au plus des archives d'un épisode long déjà montrées dans un épisode long précédent
LONG_WORDS_MIN, LONG_WORDS_MAX = 1100, 9000   # 8 à ~60 min (~150 mots/min mesurés) : le réalisateur choisit selon la matière (section 12)
WORDS_PER_ARCHIVE = 32                         # au plus ~32 mots de voix par archive différente (Béhanzin : 28, Blood River : 29)
# Ouverture : le 1er plan (le sujet de la phrase 0) reste à l'écran assez longtemps pour être vu, et en format long la
# carte vient après l'accroche. Béhanzin (12/12, long) : statue 5 s, puis 15 s de cartes pendant « le roi fait mettre
# le feu à son propre palais… ce n'est pas un accident », puis une rue d'Abomey d'aujourd'hui ; il restait 58 % des
# spectateurs à 0:15 et 35 % à 0:31. Le Short tiré de la même ouverture : 67 % ont balayé. Le spectateur doit voir ce
# que dit la voix (et ce que promet la miniature). (16/12 : une première lecture avait pris « L0@0.6 », 60 % de la
# phrase 0, pour 0,6 s ; les 1ers plans des 4 premiers épisodes durent en fait 4 à 6 s.)
RECON_MAX_SHARE = 0.25        # reconstitutions : au plus un quart de la durée (elles complètent les archives)
FIRST_SHOT_MIN = 1.5          # secondes (Short : la carte reste avant 4 s)
LONG_FIRST_SHOT_MIN = 4.0     # secondes (format long)
LONG_MAP_AFTER = 15.0         # format long : pas de carte pendant l'accroche
# Phrases d'annonce qui arrêtent le récit au moment où le spectateur décide de rester (format long, 1re minute).
ANNONCES = re.compile(r"(?i)\b(?:il faut (?:d'abord )?remonter|remontons|faire connaissance avec|"
                      r"pour comprendre (?:cette|cet|ce|ces|cela|ça|l'|la |le |les ))")
# Format long, leçons du 21/12/2026 (Blood River, notre meilleure vidéo longue, contre Béhanzin, Soumaoro et Ghana) :
# Blood River pose sa question au 88e mot (« Comment une telle armée a-t-elle pu se briser en une seule matinée ? ») ;
# Béhanzin au 1 409e, Soumaoro au 907e. Sans question tôt, le spectateur n'a aucune raison de rester (35 % restants à
# 0:31 sur Béhanzin). Ghana s'ouvrait sur Accra en 1957 alors que le titre promet un empire médiéval.
SHORT_LOOK_SINCE = "2026-12-23"  # Shorts natifs datés de ce jour ou après : look sombre et bandeaux (marque.short)
LONG_RULES_SINCE = "2026-12-22"   # épisodes datés avant : règles d'avant (Soundiata, en cours de lecture le 21/12)
LONG_QUESTION_30S = 60            # épisodes datés du 31/12/2026 et après : ~30 s de voix documentaire (~110 mots/min)
LONG_QUESTION_WORDS = 110         # ~40 s de voix grave : la 1re question (ou l'enjeu en question) avant ce mot
LONG_ANNONCE_WORDS = 160          # ~1 min : une annonce dans cette zone est une erreur (avant : simple avertissement)
LONG_RELANCE_WORDS = 400          # au-delà sans nouvelle question, avertissement : relancer la tension
DETOUR = re.compile(r"(?i)\b(?:aujourd'hui|de nos jours|actuellement|19[0-9]{2}|20[0-9]{2})\b")
# Deux vidéos de suite ne se ressemblent pas : chaque épisode choisit sa construction (`"structure"`) et ne reprend
# ni celle des 2 précédents, ni la même suite de modes musicaux que le précédent.
STRUCTURES = ("enquête", "portrait", "objet", "bataille", "trajet", "procès", "compte à rebours", "double destin",
              "lettre", "lieu")
STRUCTURE_GAP = 2
JOURNAL_MAX_WORDS = 30
JOURNAL_YEAR_MAX = 1960            # presse d'époque : de la période précoloniale et coloniale aux indépendances
# Termes de la presse coloniale qu'on n'affiche jamais à l'écran (cherchés sans accents ni majuscules).
JOURNAL_BANNED = ("negre", "negresse", "negrillon", "sauvage", "barbare", "cannibale", "anthropophage", "indigene",
                  "moricaud", "macaque", "race inferieure", "races inferieures")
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


def _has_emoji(text: str) -> bool:
    return any(unicodedata.category(c) in ("So", "Sk", "Cs") or 0x1F000 <= ord(c) <= 0x1FFFF for c in text)


def opens_on_date(text: str) -> bool:
    """La phrase commence-t-elle par une date (jour, mois ou année) dans ses premiers mots ?"""
    head = " ".join(text.split()[:6])
    return bool(DATE_OPENING.match(head))


def sameness(plan: dict, history: list[dict]) -> list[str]:
    """Ce qui ferait ressembler l'épisode aux précédents : même construction, même musique."""
    out = []
    st = (plan.get("structure") or "").strip().lower()
    if st not in STRUCTURES:
        out.append(f"« structure » manquante ou inconnue ({st or 'vide'}) : choisis la construction du récit parmi "
                   f"{', '.join(STRUCTURES)}")
    else:
        recent = [(h.get("structure") or "").lower() for h in history[-STRUCTURE_GAP:]]
        if st in recent:
            out.append(f"construction « {st} » déjà prise par un des {STRUCTURE_GAP} épisodes précédents : "
                       "change d'angle pour que les vidéos ne se ressemblent pas")
    def modes(p):
        return [tuple(sec[2:3]) + tuple(sec[4:5]) for sec in (p.get("music") or {}).get("sections", [])]
    if history and modes(plan) and modes(plan) == modes(history[-1]):
        out.append("même suite de modes et d'intensités musicales que l'épisode précédent : varie la musique")
    return out


EXTRAIT_SKIP = ("map", "ouverture", "longueur", "boucle", "date", "tic", "ressemble", "densite", "chapitres", "rythme")


def _src(v) -> str:
    """Identité d'une archive : le fichier Commons ou la référence du musée, quelle que soit la forme de l'entrée."""
    if isinstance(v, dict):
        v = v.get("file") or v.get("src") or v.get("id") or v.get("url") or json.dumps(v, sort_keys=True)
    return str(v).strip().replace("_", " ")


def deja_vu(plan: dict, shots: list[dict], history: list[dict], err, warnings) -> None:
    """Épisode long (23/12/2026, Soundiata : 54 de ses 84 archives venaient de Soumaoro, publié deux jours avant) :
    au plus 15 % des archives montrées ont déjà servi dans un épisode long précédent ; au-delà, on cherche d'autres
    archives (même lieu, autre photo ; autre objet du même musée ; gravure, manuscrit, carte ancienne)."""
    imgs = plan.get("images") or {}
    used = {s.get("image") for s in shots if s.get("image") in imgs}
    for s in shots:                                   # écrans partagés (haut / bas)
        for part in ("top", "bottom"):
            if isinstance(s.get(part), dict) and s[part].get("image") in imgs:
                used.add(s[part]["image"])
        used |= {k for k in scenes.images_de(s) if k in imgs and k not in (s.get("avec") or [])}
    seen = {}
    for h in history:
        for v in (h.get("images") or {}).values():
            seen.setdefault(_src(v), h.get("slug") or h.get("title", "?"))
    again = sorted(k for k in used if _src(imgs[k]) in seen)
    if not used or not again:
        return
    part = len(again) / len(used)
    msg = (f"{len(again)} archives sur {len(used)} ({part:.0%}) déjà montrées dans un épisode long précédent "
           f"(au plus {DEJA_VU_MAX:.0%}) : " + ", ".join(f"{k} ({seen[_src(imgs[k])]})" for k in again[:40])
           + (" …" if len(again) > 40 else "") + " ; remplace-les par d'autres archives du même lieu ou du même objet")
    if part > DEJA_VU_MAX:
        err("deja_vu", msg)
    else:
        warnings.append(f"[deja_vu] {msg}")


def check(plan: dict, shots: list[dict], history: list[dict] | None = None,
          episode_date: str | None = None) -> tuple[list[str], list[str]]:
    """Voir _check ; un Short tiré d'un épisode long (`extrait_de`) garde les règles des documents (journal, film,
    bruitage, répétition, titre) mais pas celles d'écriture d'un Short original (le texte vient de l'épisode long)."""
    errors, warnings = _check(plan, shots, history, episode_date)
    if plan.get("extrait_de"):
        skip = tuple(f"[{r}]" for r in EXTRAIT_SKIP)
        errors = [e for e in errors if not e.startswith(skip)]
        warnings = [w for w in warnings if not w.startswith(skip)]
    return errors, warnings


def _check(plan: dict, shots: list[dict], history: list[dict] | None = None,
           episode_date: str | None = None) -> tuple[list[str], list[str]]:
    """(erreurs, avertissements) pour un plan dont les plans `shots` ont leurs temps `t0`/`t1` résolus.

    `history` : les plans des épisodes précédents (du plus ancien au plus récent) ; None = pas de contrôle des tics
    (anciens épisodes rendus à nouveau)."""
    errors, warnings = [], []
    ok = plan.get("lint_ok", {}) or {}

    def err(rule: str, msg: str) -> None:
        (warnings if rule in ok else errors).append(f"[{rule}] {msg}" + (f" (exception : {ok[rule]})" if rule in ok else ""))

    mi = plan.get("miniature_image")
    if mi and mi not in (plan.get("images") or {}) and mi not in (plan.get("reconstitutions") or {}):
        err("miniature", f"miniature_image « {mi} » absente de \"images\" : la miniature est une archive du sujet")
    # paroles d'archives (paroles.py) : contrôlées à part ; les règles d'écriture ne portent que sur le narrateur
    err_paroles(plan, err)
    err_citations(shots or plan.get("shots", []), err)
    full = plan
    has_parole = any(ln.get("parole") for ln in plan.get("lines", []))
    plan = dict(plan, lines=[ln for ln in plan.get("lines", []) if not ln.get("parole")])

    if history is not None:
        for m in tics(plan, history):
            err("tic", m)
    # playlist (23/12/2026) : chaque épisode nomme sa collection, c'est sa playlist YouTube
    if episode_date and episode_date >= "2026-12-24" and plan.get("collection") not in COLLECTIONS:
        err("collection", f"\"collection\" : une de {', '.join(COLLECTIONS)} (docs/frontieres.md, Positionnement) ; "
                          "c'est la playlist YouTube de l'épisode")
    if plan.get("format") == "long" and history and episode_date and episode_date >= DEJA_VU_SINCE:
        deja_vu(plan, shots or plan.get("shots", []), history, err, warnings)

    lines = plan.get("lines", [])
    if lines and opens_on_date(lines[0].get("text", "")):
        err("date", f"la 1re phrase ouvre sur une date (« {lines[0]['text'][:50]} ») : ouvre sur le paradoxe, "
                    "la date vient après")

    hd = str(plan.get("hook_date", "")).strip()
    if hd and (len(hd) > 18 or not re.search(r"\d{3,4}", hd)):
        err("hook", f"hook_date « {hd} » : une année (« 1892 »), avec le lieu au besoin (« 1891 · KATANGA »), "
                    "18 caractères au plus")
    long = plan.get("format") == "long"
    if not long and not plan.get("extrait_de") and history is not None and episode_date and episode_date >= SHORT_PUBLIC_SINCE:
        short_public(plan, history, err)
        if episode_date >= SHORT_NET_SINCE:
            chute(full, err)
    if not plan.get("extrait_de") and history is not None and episode_date and episode_date >= miniatures.SINCE:
        meme = [h for h in history if h.get("format", "short") == plan.get("format", "short")]
        for m in miniatures.problemes(plan, meme):
            err("miniature", m)
    vl = plan.get("videos_liees")
    if vl is not None and not (isinstance(vl, list) and 1 <= len(vl) <= 3 and all(
            isinstance(v, dict) and v.get("titre") and re.match(r"https://(?:www\.)?(?:youtube\.com/|youtu\.be/)", str(v.get("url", ""))) for v in vl)):
        err("videos_liees", "\"videos_liees\" : 1 à 3 {\"titre\": …, \"url\": \"https://www.youtube.com/…\"}, copiés de .stats/frontieres/stats.md")
    doc = documentaire.concerne(plan, episode_date)
    if doc:
        documentaire.controler(full, shots, err, warnings, episode_date)
    if not long and not plan.get("extrait_de") and history and episode_date and episode_date >= SHORT_LOOK_SINCE:
        prev = next((h for h in reversed(history) if h.get("format", "short") == "short" and not h.get("extrait_de")), None)
        if prev is not None and not any(ln.get("parole") for ln in prev.get("lines", [])) \
                and not has_parole and not plan.get("note_voix_archives"):
            err("voix", "un Short sur deux fait entendre une vraie voix, et le précédent n'en avait pas : carnet, "
                        "recherche et écoute (paroles.py) ; sans voix libre trouvée, écris pourquoi dans "
                        "\"note_voix_archives\" (fichiers écoutés, ce qu'on y entend)")
    if not long and not plan.get("extrait_de") and episode_date and episode_date >= SHORT_LOOK_SINCE:
        if plan.get("grade", "sombre") != "sombre" or plan.get("sous_titres", "bandeaux") != "bandeaux":
            err("look", f"Short : \"grade\": \"sombre\" et \"sous_titres\": \"bandeaux\" (look de tous les Shorts depuis le "
                        f"23/12/2026 ; ici {plan.get('grade')!r} / {plan.get('sous_titres')!r}) : enlève ces clés du plan")
    if long and (episode_date is None or episode_date >= LONG_RULES_SINCE):
        long_story_rules(lines, err, warnings, LONG_QUESTION_30S if episode_date and episode_date >= miniatures.SINCE else LONG_QUESTION_WORDS)
    if shots:
        s0 = shots[0]
        first_min = LONG_FIRST_SHOT_MIN if long else FIRST_SHOT_MIN
        if s0.get("type", "image") != "map" and s0["t1"] - s0["t0"] < first_min:
            err("ouverture", f"1er plan de {s0['t1'] - s0['t0']:.1f} s (minimum {first_min:g} s) : le sujet de la "
                             "1re phrase reste à l'écran le temps qu'on le voie")
        if s0.get("type", "image") == "image" and s0.get("keys"):
            h = float(s0["keys"][0][3])
            if h > FIRST_SHOT_MAX_H and not doc:
                err("ouverture", f"1er plan trop large (h = {h:g} > {FIRST_SHOT_MAX_H}) : le sujet doit remplir "
                                 "au moins la moitié de l'écran dès la 1re image")
        # 22/12/2026 : la carte n'est plus obligatoire (une carte dans chaque vidéo fait « automatique ») ; elle vient
        # quand le récit dit le lieu. En format long, jamais pendant l'accroche.
        maps = [s for s in shots if s.get("type") == "map"]
        if maps and long and maps[0]["t0"] < LONG_MAP_AFTER:
            err("map", f"carte à {maps[0]['t0']:.1f} s : en format long, l'accroche montre ce que dit la voix (le "
                       f"personnage, l'objet, la scène) ; la carte vient après {LONG_MAP_AFTER:g} s, quand le récit "
                       "situe le lieu")
        if long and episode_date is not None and episode_date < LONG_RULES_SINCE:
            for i, ln in enumerate(lines[:15]):
                if ANNONCES.search(ln.get("text", "")):
                    warnings.append(f"[annonce] phrase {i} (« {ln['text'][:60]} ») : une annonce (« il faut remonter "
                                    "le temps », « faire connaissance avec… ») arrête le récit dans la 1re minute ; "
                                    "entre dans le passé par un fait ou une image")
        if long and any(x.get("type") == "card" and x.get("chapitre") for x in shots):
            err("chapitres", "carton de chapitre à l'écran : le format long est un récit continu ; marque les "
                             "repères YouTube sur les phrases (\"repere\": \"titre\"), sans rien afficher")

    for k, s in enumerate(shots):
        if s.get("type") != "journal":
            continue
        q = s.get("quote", "")
        if q and len(q.split()) > JOURNAL_MAX_WORDS:
            err("journal", f"plan {k} : extrait de journal de {len(q.split())} mots (maximum {JOURNAL_MAX_WORDS}, "
                           "il doit se lire pendant qu'on l'entend)")
        years = [int(y) for y in re.findall(r"\b(1[6-9]\d\d|20\d\d)\b", s.get("source", ""))]
        if q and not years:
            err("journal", f"plan {k} : extrait sans « source » datée (journal et date, ex. "
                           "« Le Petit Journal, 20 novembre 1892 »)")
        elif q and (min(years) > JOURNAL_YEAR_MAX or re.search(r"(?i)exposition|panneau|cartel|musée|site", s["source"])):
            err("journal", f"plan {k} : « {s['source']} » n'est pas un journal d'époque : le plan journal montre la "
                           f"presse du temps des faits (jusqu'à {JOURNAL_YEAR_MAX}) ; un panneau ou un site récent "
                           "se cite dans la voix ou en étiquette")
        low = _norm(q)
        bad = [w for w in JOURNAL_BANNED if w in low]
        if bad:
            err("journal", f"plan {k} : l'extrait contient un terme raciste de la presse coloniale (« {bad[0]} ») : "
                           "choisis un autre passage, ou dis dans la voix ce qu'écrivait la presse sans l'afficher")

    scenes.controler(plan, shots, err, episode_date)
    err_films(plan, shots, err)
    err_reconstitutions(plan, shots, err, doc and documentaire.varie(plan, episode_date),
                        bool(episode_date and episode_date >= miniatures.SINCE))
    if episode_date and episode_date >= carte.SINCE:
        for k, x in enumerate(shots):
            for m in carte.problemes(x) if x.get("type") == "map" else []:
                err("carte", f"plan {k} : {m}")
    from .sons import BRUITAGES
    for b in plan.get("bruitages", []):
        if b.get("son") not in BRUITAGES:
            err("bruitage", f"bruitage « {b.get('son')} » inconnu (au choix : {', '.join(BRUITAGES)})")
    if long:                                        # un plan d'image très long fait diaporama : à couper
        for k, s in enumerate(shots):
            if s.get("type", "image") in ("image", "reconstitution") and s["t1"] - s["t0"] > (15 if doc else 12):
                warnings.append(f"[rythme] plan {k} : image fixe de {s['t1'] - s['t0']:.0f} s : coupe-le en deux "
                                "cadrages ou remplace une partie par un autre document")

    uses = Counter(s.get("image") for s in shots if s.get("image"))
    for key, n in uses.items():
        if n > MAX_IMAGE_USES and not long:            # format long : règle des passages, juste en dessous
            err("repetition", f"l'archive « {key} » revient {n} fois (maximum {MAX_IMAGE_USES})")
    if long and shots:
        # Format long : une archive ne revient pas (Soumaoro, 16/12 : 29 archives montrées deux fois en 7 min, ça se
        # voit). Deux cadrages qui se suivent du même document comptent pour un passage ; seule l'image d'ouverture
        # peut revenir dans le dernier sixième (la fin revient sur l'ouverture, section 12).
        end = max(s["t1"] for s in shots)
        first = shots[0].get("image")
        runs: dict[str, list[float]] = {}
        prev = None
        for s in shots:
            key = s.get("image")
            if key and key != prev:
                runs.setdefault(key, []).append(s["t0"])
            prev = key
        for key, starts in runs.items():
            again = starts[1:]
            if key == first:
                again = [t for t in again if t < end * 5 / 6]
            if again:
                err("repetition", f"l'archive « {key} » revient à {', '.join(f'{t:.0f} s' for t in again)} : en format "
                                  "long, chaque document ne passe qu'une fois (cherche-en un autre : sources.py)")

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
        if doc:
            break                                 # style documentaire : aucun effet de relief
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
    if new and lines:
        for m in sameness(plan, history):
            err("ressemble", m)
    if long and new and not (plan.get("rarete") or {}).get("angle"):
        err("rarete", "pas de \"rarete\" : cherche d'abord le sujet sur YouTube (rarete.py, section 1) et note le "
                      "verdict et l'angle que les autres vidéos n'ont pas")
    if long:
        n_words = sum(len(re.findall(r"[\wÀ-ÿ'’-]+", ln.get("say") or ln.get("text", ""))) for ln in lines)  # noqa: RUF001
        words_min = documentaire.MOTS_MIN if doc else LONG_WORDS_MIN
        if n_words and not words_min <= n_words <= LONG_WORDS_MAX:
            err("longueur", f"voix de {n_words} mots : un épisode long en fait {words_min} à {LONG_WORDS_MAX} "
                            "(8 à 60 min)")
        if shots and n_words:                     # une vidéo longue avec peu d'images répète tout : refusée
            docs = {s.get("image") or s.get("film") for s in shots if s.get("image") or s.get("film")}
            docs |= {(s.get("top") or {}).get("image") for s in shots} - {None}
            docs |= {(s.get("bottom") or {}).get("image") for s in shots} - {None}
            docs |= {f"film:{s.get('film')}:{s.get('start')}" for s in shots if s.get("type") == "film"}
            per = documentaire.MOTS_PAR_ARCHIVE if doc else WORDS_PER_ARCHIVE
            need = n_words / per
            if len(docs) < need:
                err("densite", f"{n_words} mots pour {len(docs)} archives différentes : il en faut au moins "
                               f"{need:.0f} (une pour ~{per} mots). Trouve d'autres archives ou "
                               "raccourcis le récit : la longueur se mérite par la matière, pas par le texte")
        return errors, warnings                   # pas de boucle ni de limite de Short en format long
    if new:
        n_words = sum(len(re.findall(r"[\wÀ-ÿ'’-]+", ln.get("say") or ln.get("text", ""))) for ln in lines)  # noqa: RUF001
        if n_words > SHORT_WORDS_LIMIT:
            err("longueur", f"voix de {n_words} mots (~{n_words / 2.6:.0f} s) : au-delà de {SHORT_WORDS_LIMIT} mots, la "
                            "vidéo dépasse 3 min et YouTube n'en fait plus un Short")
        elif n_words < WORDS_MIN:
            warnings.append(f"[longueur] voix de {n_words} mots seulement (au moins {WORDS_MIN} conseillés)")
    if shots and not long:                        # la vraie durée, une fois la voix lue : toujours un Short
        dur = max(s["t1"] for s in shots)
        if dur > SHORT_MAX_SECONDS:
            errors.append(f"[duree] vidéo de {dur:.0f} s (maximum {SHORT_MAX_SECONDS:.0f} s) : au-delà de 3 min, "
                          "YouTube n'en fait plus un Short ; coupe des phrases et relis la voix (jamais d'exception)")
    img_shots = [s for s in shots if s.get("image")]
    if len(img_shots) > 1 and img_shots[-1]["image"] != img_shots[0]["image"]:
        msg = ("la dernière archive n'est pas celle du début : une fin qui renvoie à la 1re image donne envie de "
               "revoir (les revisionnages comptent énormément pour un Short)")
        if new:
            err("boucle", msg)
        else:
            warnings.append(f"[boucle] {msg}")
    return errors, warnings


def long_story_rules(lines: list[dict], err, warnings: list[str], limite: int = LONG_QUESTION_WORDS) -> None:
    """Format long : une question dans les ~40 premières secondes, pas d'annonce dans la 1re minute, pas de détour
    par le présent dans l'ouverture, et une relance au moins tous les ~400 mots (docs/frontieres.md, section 12,
    « Ce qui retient »)."""
    words, first_q, last_q, gaps = 0, None, 0, []
    for i, ln in enumerate(lines):
        tx = ln.get("text", "")
        if words < LONG_ANNONCE_WORDS and ANNONCES.search(tx):
            err("annonce", f"phrase {i} (« {tx[:60]} ») : une annonce (« il faut remonter le temps », « pour "
                           "comprendre… ») dans la 1re minute arrête le récit ; entre dans le passé par un fait")
        if "?" in tx:
            if first_q is None:
                first_q = words
            if words - last_q > LONG_RELANCE_WORDS and last_q:
                gaps.append((last_q, words))
            last_q = words
        words += len(tx.split())
    if first_q is None or first_q > limite:
        where = f"au mot {first_q}" if first_q is not None else "absente"
        err("question", f"1re question {where} : pose l'enjeu en question avant le mot {limite} "
                        f"(~{30 if limite == LONG_QUESTION_30S else 40} s), comme Blood River (« Comment une telle armée a-t-elle pu se briser en une seule "
                        "matinée ? », mot 88) ; sans elle, le spectateur n'a pas de raison de rester")
    if first_q is not None and words - last_q > LONG_RELANCE_WORDS:
        gaps.append((last_q, words))
    for a, b in gaps:
        warnings.append(f"[relance] du mot {a} au mot {b} sans nouvelle question : relance la tension (une menace, "
                        "un doute, « mais ce qu'il ignore… ») au moins tous les ~400 mots")
    for i, ln in enumerate(lines[:4]):
        m = DETOUR.search(ln.get("text", ""))
        if m:
            warnings.append(f"[detour] phrase {i} (« {m.group(0)} ») : l'ouverture passe par le présent ou le XXe "
                            "siècle ; montre d'abord la scène que promettent le titre et la miniature, le présent "
                            "vient à la fin (« ce qu'il en reste »)")


SHORT_PUBLIC_SINCE = "2026-12-27"   # Shorts datés de ce jour ou après : 10 accroches, vraie question, série du créateur
ACCROCHES_MIN, ACCROCHE_MOTS = 10, 9
QUESTION_VIDE = re.compile(r"\b(?:connaissai[st]|savai[st]|connaissiez|saviez|connais|savez)(?:\s+|-)?(?:tu|vous)\b"
                           r"|\b(?:tu|vous)\s+(?:le\s+|la\s+|les\s+)?(?:connaissais|savais|connaissiez|saviez)\b", re.IGNORECASE)
SUJETS = Path(__file__).resolve().parents[3] / "episodes" / "frontieres" / "sujets.md"


def series(path: Path = SUJETS) -> list[str]:
    """Noms des séries du créateur, lus dans les titres de sujets.md (« ## Série 9 : La colonisation… », « ## Hors série : … »)."""
    if not path.exists():
        return []
    return re.findall(r"^## (?:Série \d+|Hors série) : (.+?)\s*$", path.read_text(encoding="utf-8"), re.MULTILINE)


def _plat(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    return " ".join(re.findall(r"\w+", "".join(c for c in t if not unicodedata.combining(c))))


def _question(plan: dict) -> str:
    """Dernière phrase de la légende, hashtags retirés."""
    text = re.sub(r"\s*#\w+", "", plan.get("caption") or "").strip()
    return re.split(r"(?<=[.!?…])\s+", text)[-1] if text else ""


def short_public(plan: dict, history: list[dict], err) -> None:
    """Short natif (27/12/2026, demande du créateur) : l'accroche est choisie parmi 10, la légende pose une question qui se
    discute, et le Short appartient à une série de sujets.md (docs/frontieres.md, section 14)."""
    acc = [str(a) for a in plan.get("accroches") or []]
    if len({_plat(a) for a in acc}) < ACCROCHES_MIN:
        err("accroche", f"\"accroches\" : {len(acc)} proposition(s), il en faut {ACCROCHES_MIN} différentes avant de choisir le hook")
    longues = [a for a in acc if len(a.split()) > ACCROCHE_MOTS]
    if longues:
        err("accroche", f"accroche de plus de {ACCROCHE_MOTS} mots : « {longues[0]} »")
    hook = _plat(" ".join(plan.get("hook") or []))
    if acc and hook not in {_plat(a) for a in acc}:
        err("accroche", "le \"hook\" à l'écran doit être une des \"accroches\" proposées, mot pour mot")
    q = _question(plan)
    if not q.endswith("?"):
        err("reaction", "la légende finit par une question (avant les hashtags)")
    elif QUESTION_VIDE.search(q):
        err("reaction", f"« {q} » se répond par oui ou non : pose un choix de l'histoire qui se discute (« Ménélik devait-il "
                        "faire la guerre pour un seul mot ? »)")
    elif _plat(q) in {_plat(_question(h)) for h in history}:
        err("reaction", f"question déjà posée dans un épisode précédent : « {q} »")
    noms = series()
    if noms and (plan.get("serie") or {}).get("nom") not in noms:
        err("serie", "\"serie\": {\"nom\": …} : la série du sujet, telle qu'écrite dans sujets.md : " + " ; ".join(noms))


CHUTE_PARTAGE, CHUTE_REPRISE = 3, 0.60     # mots de l'accroche repris, part de mots déjà dits (17 Shorts relus le 30/12 : 11 au-delà)
CHUTE_VIDES = set("avec dans pour mais leur leurs elle elles cette ceux celle celui sont etait avait avaient plus tard tres sans sous "
                  "vers apres avant encore toujours aussi comme quand meme tout tous toute etre fait faire avoir depuis aujourd entre "
                  "alors".split())
ECRAN_MOTS, ECRAN_SIGNES = 9, 48


def _pleins(t: str) -> set[str]:
    """Mots pleins d'une phrase, ramenés à leurs 5 premières lettres (« peuple », « peuples »)."""
    return {w[:5] for w in _plat(t).split() if (len(w) > 3 or w.isdigit()) and w not in CHUTE_VIDES}


def chute(plan: dict, err) -> None:
    """Fin d'un Short (30/12/2026) : le dernier fait ou la dernière parole, puis plus rien. Ni résumé, ni accroche redite ;
    la question est à l'écran (`question_ecran`), pas dans la voix."""
    lines = plan.get("lines") or []
    if len(lines) > 3 and not lines[-1].get("parole"):
        fin = str(lines[-1].get("text", "")); z = _pleins(fin)
        debut = _pleins(f"{lines[0].get('text', '')} {' '.join(plan.get('hook') or [])}")
        deja = set().union(*(_pleins(str(x.get("traduction") or x.get("text", ""))) for x in lines[:-1]))
        if fin.rstrip(" »\"").endswith("?"):
            err("chute", "la voix finit sur une question : finis sur le dernier fait, la question va dans \"question_ecran\"")
        elif len(z & debut) >= CHUTE_PARTAGE or (len(z) > 2 and len(z & deja) / len(z) >= CHUTE_REPRISE):
            err("chute", f"la dernière phrase redit ce qu'on vient d'entendre (« {fin[:70]} ») : supprime-la, ou finis sur un "
                         "fait nouveau ou une citation. La boucle se fait par l'image (la 1re archive revient), pas par la phrase")
    q = str(plan.get("question_ecran") or "").strip()
    if not q.endswith("?") or len(q.split()) > ECRAN_MOTS or len(q) > ECRAN_SIGNES:
        err("ecran", f"\"question_ecran\" : une question de {ECRAN_MOTS} mots et {ECRAN_SIGNES} signes au plus, lue en 3 s à la fin "
                     "(« Kaunda avait-il le choix ? »)")
    elif QUESTION_VIDE.search(q) or not _pleins(q) & set().union(*(_pleins(str(x.get("text", ""))) for x in lines or [{}])):
        err("ecran", f"« {q} » irait sous n'importe quelle vidéo : pose-la sur cette histoire, avec un de ses noms")


TEXT_RULES = ("chute", "ecran", "miniature", "videos_liees", "tic", "date", "longueur", "titre", "question", "annonce", "parole", "citation", "look", "voix", "collection",
              "accroche", "reaction", "serie", "recit", "scenes", "temoins", "doute", "adversaire")


def text_errors(plan: dict, history: list[dict] | None = None, episode_date: str | None = None) -> list[str]:
    """Règles qui ne dépendent que du texte : vérifiées AVANT la voix, pour ne pas dépenser le quota Gemini sur une
    voix que la planche refusera ensuite (Abomey, 12/12 : 119 mots refusés après génération, quota épuisé)."""
    if plan.get("extrait_de"):
        return []                                   # texte et voix repris de l'épisode long
    errors, _ = check(plan, [], history, episode_date)
    return [e for e in errors if e.startswith(tuple(f"[{r}]" for r in TEXT_RULES))]


def err_reconstitutions(plan: dict, shots: list[dict], err, libre: bool = False, miniature_ia: bool = False) -> None:
    """Images générées (reconstitutions.py) : une fiche complète, l'étiquette à l'écran, jamais une fausse photo,
    jamais plus d'un quart de la durée ; ambiances (fx.atmo) honnêtes sur les archives."""
    from .frames import ATMOS
    from .reconstitutions import FAUX_WORDS, FICHES_MAX, FIELDS, INTERDITS_REALISTE, PHOTO_WORDS, STYLES
    fiches = plan.get("reconstitutions") or {}
    archives = set(plan.get("images") or {})
    for key, f in fiches.items():
        if key in archives:
            err("reconstitution", f"« {key} » est à la fois une archive et une reconstitution : deux clés différentes")
        manque = [x for x in FIELDS if not f.get(x)]
        if manque:
            err("reconstitution", f"fiche « {key} » incomplète ({', '.join(manque)}) : sujet, prompt, ce qui est "
                                  "connu, ce qui est inventé et au moins une source")
        low = (f.get("prompt") or "").lower()
        style = f.get("style") or "gravure"
        if style not in STYLES:
            err("reconstitution", f"fiche « {key} » : style « {style} » inconnu ({', '.join(STYLES)})")
        if libre and "seed" not in f:
            err("reconstitution", f"fiche « {key} » : regarde les 3 tirages (build/reconstitutions.jpg) et écris le \"seed\" du plus juste")
        if style == "realiste":
            if not libre:
                err("reconstitution", f"fiche « {key} » : le style réaliste est réservé aux épisodes longs du 30/12/2026 et après")
            if f.get("personnage"):
                err("reconstitution", f"fiche « {key} » : jamais une personne réelle en style réaliste ({f['personnage']}) : \"encre\" ou \"gravure\"")
            faux = [w for w in FAUX_WORDS if re.search(rf"\b{re.escape(w)}", low)]
            if faux:
                err("reconstitution", f"fiche « {key} » : « {faux[0]} » dans le prompt en ferait une fausse archive")
            non = [w for w in INTERDITS_REALISTE if re.search(rf"\b{re.escape(w)}\b", low)]
            if non:
                err("reconstitution", f"fiche « {key} » : « {non[0]} » : en style réaliste, seulement un objet, un lieu, des mains ou une "
                                      "silhouette ; ni visage, ni foule, ni violence, ni enfant")
            if plan.get("miniature_image") == key and not miniature_ia:     # permise depuis le 31/12/2026 (créateur)
                err("reconstitution", f"« {key} » en miniature : la miniature est une archive, pas une image réaliste générée")
        photo = [] if style == "realiste" else [w for w in PHOTO_WORDS if re.search(rf"\b{re.escape(w)}", low)]
        if photo:
            err("reconstitution", f"fiche « {key} » : « {photo[0]} » dans le prompt ; une reconstitution ne doit "
                                  "jamais imiter une photographie (le style gravure est ajouté seul)")
        if f.get("personnage") and re.search(r"\b(portrait|close-up|face|visage)\b", low):
            err("reconstitution", f"fiche « {key} » : {f['personnage']} n'a pas de portrait authentique ; pas de "
                                  "visage inventé en gros plan (de dos, en silhouette, dans l'ombre)")
    if libre and len(fiches) > FICHES_MAX:
        err("reconstitution", f"{len(fiches)} reconstitutions (maximum {FICHES_MAX}) : elles complètent les archives")
    total = sum(s["t1"] - s["t0"] for s in shots) or 1.0
    recon = 0.0
    for k, s in enumerate(shots):
        kind = s.get("type", "image")
        key = s.get("image")
        if kind == "reconstitution":
            recon += s["t1"] - s["t0"]
            if key not in fiches:
                err("reconstitution", f"plan {k} : « {key} » n'a pas de fiche dans \"reconstitutions\"")
        elif key in fiches:
            err("reconstitution", f"plan {k} : la reconstitution « {key} » est montrée en plan « {kind} », sans "
                                  "l'étiquette ; mets \"type\": \"reconstitution\"")
        atmo = s.get("fx", {}).get("atmo")
        if atmo is None:
            continue
        if atmo not in ATMOS:
            err("atmo", f"plan {k} : ambiance « {atmo} » inconnue (au choix : {', '.join(ATMOS)})")
        elif atmo in ("fumee", "braises") and kind != "reconstitution" and not s["fx"].get("atmo_source"):
            err("atmo", f"plan {k} : {atmo} sur une archive ; seulement si le document montre déjà un feu ou une "
                        "fumée, dit dans fx.atmo_source (sinon : une reconstitution, ou \"lueur\" / \"poussiere\")")
    if recon / total > RECON_MAX_SHARE:
        err("reconstitution", f"reconstitutions à l'écran {recon / total:.0%} du temps (maximum "
                              f"{RECON_MAX_SHARE:.0%}) : elles complètent les archives, elles ne les remplacent pas")


def err_films(plan: dict, shots: list[dict], err) -> None:
    """Films d'archives (films.py) : courts, jamais accélérés, une ponctuation et pas le fond de la vidéo."""
    from . import films
    fs = [s for s in shots if s.get("type") == "film"]
    if not fs:
        return
    declared = plan.get("films") or {}
    seen = Counter()
    for k, s in enumerate(shots):
        if s.get("type") != "film":
            continue
        d = s["t1"] - s["t0"]
        if s.get("film") not in declared:
            err("film", f"plan {k} : film « {s.get('film')} » absent de \"films\"")
        if d > films.MAX_SECONDS + 0.05:
            err("film", f"plan {k} : film de {d:.1f} s (maximum {films.MAX_SECONDS:g} s) : coupe plus tôt ou "
                        "reprends un autre passage du film plus loin")
        if d < films.MIN_SECONDS - 0.05:
            err("film", f"plan {k} : film de {d:.1f} s (minimum {films.MIN_SECONDS:g} s) : un plan filmé doit se voir")
        sp = float(s.get("speed", 1.0))
        if not 0.5 <= sp <= 1.0:
            err("film", f"plan {k} : vitesse {sp:g} : de 0,5 (ralenti) à 1 ; jamais accéléré (effet comique)")
        seen[(s.get("film"), films.parse_start(s.get("start", 0)))] += 1
    for (key, st), n in seen.items():
        if n > 1:
            err("film", f"le passage {st:g} s du film « {key} » revient {n} fois : chaque plan filmé est unique")
    total = sum(s["t1"] - s["t0"] for s in fs)
    dur = max(s["t1"] for s in shots) or 1
    if total > films.MAX_SHARE * dur:
        err("film", f"{total:.0f} s de films sur {dur:.0f} s ({100 * total / dur:.0f} %, maximum "
                    f"{100 * films.MAX_SHARE:.0f} %) : les films ponctuent, les archives fixes racontent")


CITATION_MAX_WORDS = 45
CITATION_MAX_SENTENCES = 2


def err_citations(shots: list[dict], err) -> None:
    """Carton citation : les mots exacts d'une personnalité, courts (droit de citation) et toujours sourcés."""
    for k, s in enumerate(shots):
        if s.get("type") != "citation":
            continue
        text = str(s.get("text", "")).strip()
        n = len(text.split()); ph = len([x for x in re.split(r"(?<=[.!?…])\s+", text) if x.strip()])
        if not text:
            err("citation", f"plan {k} : citation sans texte")
        if n > CITATION_MAX_WORDS or ph > CITATION_MAX_SENTENCES:
            err("citation", f"plan {k} : citation de {n} mots, {ph} phrases (maximum {CITATION_MAX_WORDS} mots, "
                            f"{CITATION_MAX_SENTENCES} phrases) : une citation courte, pas un passage du discours")
        for f in ("qui", "source", "image"):
            if not str(s.get(f, "")).strip():
                err("citation", f"plan {k} : champ « {f} » manquant (qui parle, où et quand, sur quelle image)")


def err_paroles(plan: dict, err) -> None:
    """Paroles d'archives (paroles.py) : la vraie voix, libre ou sous licence prouvée, courte, jamais en ouverture."""
    from . import paroles as P
    from .films import parse_start
    lines = plan.get("lines", [])
    entries = plan.get("paroles") or {}
    pl = [(i, ln) for i, ln in enumerate(lines) if ln.get("parole")]
    if not pl:
        return
    fmt = "long" if plan.get("format") == "long" else "short"
    for key, e in entries.items():
        if P.licensed(e):
            for f in ("licence", "titulaire", "preuve"):
                if not str(e.get(f, "")).strip():
                    err("parole", f"parole {key} : enregistrement hors Commons sans « {f} » : sans licence écrite du "
                                  "titulaire, ses mots passent en carton citation")
        elif not str(e.get("file", "") or e.get("loc", "") or e.get("nara", "") or e.get("jfk", "")).strip():
            err("parole", f"parole {key} : ni « file » (Wikimedia Commons), ni « loc » (Library of Congress), ni "
                          "« nara » (Archives nationales américaines), ni « jfk » (Bibliothèque Kennedy), ni « fichier » (sous licence)")
        for f in ("qui", "titre"):
            if not str(e.get(f, "")).strip():
                err("parole", f"parole {key} : champ « {f} » manquant (affiché à l'écran : qui parle)")
        hit = P.VOICE_AI.search(" ".join(str(v) for v in e.values()))
        if hit:
            err("parole", f"parole {key} : « {hit.group(0)} » : jamais de voix recréée par IA, seulement la vraie")
    total = 0.0
    for i, ln in pl:
        key = ln["parole"]
        if key not in entries:
            err("parole", f"phrase {i} : parole « {key} » absente de \"paroles\"")
        if i == 0:
            err("parole", "la 1re phrase est une parole d'archive : l'accroche est au narrateur (la scène, la question)")
        try:
            a, b = parse_start(ln.get("start", 0)), parse_start(ln.get("end", 0))
        except ValueError:
            err("parole", f"phrase {i} : start / end illisibles"); continue
        d = b - a; total += max(0.0, d)
        if d < P.MIN_SECONDS or d > P.MAX_SECONDS[fmt]:
            err("parole", f"phrase {i} : extrait de {d:.1f} s (de {P.MIN_SECONDS:g} à {P.MAX_SECONDS[fmt]:g} s) : "
                          "la personne dit une idée, le narrateur reprend")
        if not str(ln.get("text", "")).strip():
            err("parole", f"phrase {i} : transcription manquante (« text », mot pour mot)")
    narr_words = sum(len(str(ln.get("text", "")).split()) for ln in lines if not ln.get("parole"))
    narr_s = narr_words / 2.6
    if total > P.MAX_SHARE[fmt] * (total + narr_s):
        err("parole", f"{total:.0f} s de paroles d'archives pour ~{narr_s:.0f} s de narration (maximum "
                      f"{P.MAX_SHARE[fmt]:.0%}) : elles ponctuent le récit, elles ne le remplacent pas")
