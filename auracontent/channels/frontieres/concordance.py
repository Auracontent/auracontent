"""L'image montre-t-elle ce que dit la voix ? (23/12/2026, demande du créateur : « il dit des choses qu'on ne voit
pas, et l'image montre autre chose »).

Pendant `stills`, chaque plan est regardé par Gemini avec la phrase que la voix dit pendant ce plan (8 plans par
requête : une douzaine de requêtes pour un épisode long). Réponse par plan : « oui » (on voit ce qui est dit),
« partiel » (le lieu ou l'époque, pas la chose dite), « non » (sans rapport). Les « non » s'affichent avec ce que
Gemini voit ; au-delà de 15 % de plans « non », la planche refuse (`[concordance]`, épisodes datés du 24/12/2026 ou
après). Résultat gardé dans `concordance.json`.

Épisodes longs datés du 28/12/2026 et après : le contrôle est OBLIGATOIRE (Suez : 15 plans jugés sur 127, déposé quand
même). Il faut une réponse pour 90 % des plans et au plus 8 % de « non ». Sans réponse de Gemini, `Incomplet` : la suite au
prochain lancement, seuls les plans manquants sont redemandés ; après 3 lancements, le réalisateur regarde lui-même les
plans restants. Shorts et anciens épisodes : sans réponse, rien n'est bloqué.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import time

import requests

MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
BATCH = 8
MAX_NON = 0.15
SINCE = "2026-12-24"
OBLIGATOIRE_SINCE = "2026-12-28"   # épisodes longs datés de ce jour ou après
MAX_NON_LONG, COUVERTURE = 0.08, 0.90
PASSES, ATTENTE = 3, 45            # essais pour les plans sans réponse, secondes entre deux (limite par minute)
PROMPT = (
    "Tu contrôles un documentaire d'histoire. Pour chaque image numérotée, la voix off dit la phrase indiquée pendant "
    "que l'image est à l'écran. Dis si l'image MONTRE ce que dit la phrase : « oui » (la personne, l'objet, le lieu ou "
    "l'action dont parle la phrase est visible, ou une archive qui l'illustre directement : portrait, carte du lieu "
    "nommé, objet cité), « partiel » (même lieu, même époque ou même thème, mais pas la chose dite), « non » (sans "
    "rapport, ou contradictoire : la voix parle d'une bataille et on voit un marché). Une étiquette incrustée en bas "
    "de l'image dit ce que c'est. Réponds par un tableau JSON : [{\"plan\": n, \"accord\": \"oui|partiel|non\", "
    "\"vu\": \"ce qu'on voit, 8 mots\", \"pourquoi\": \"10 mots\"}], rien d'autre.")


class Incomplet(Exception):
    """Contrôle obligatoire sans assez de réponses : l'épisode attend le prochain lancement."""

    def __init__(self, manquants: list[int], total: int):
        self.manquants, self.total = manquants, total
        super().__init__(f"contrôle image / voix : {total - len(manquants)} plans jugés sur {total}, la suite au prochain lancement")


def _cle(shot: dict) -> str:
    """Ce que montre le plan, sans ses temps : la réponse reste valable tant que l'image et la phrase ne changent pas."""
    return hashlib.sha1(json.dumps({k: v for k, v in shot.items() if k not in ("t0", "t1")}, sort_keys=True,
                                   default=str).encode()).hexdigest()[:12]


def _deja(path) -> list[dict]:
    try:
        out = json.loads(path.read_text(encoding="utf-8"))
        return [x for x in out if isinstance(x, dict)] if isinstance(out, list) else []
    except (OSError, ValueError):
        return []


def said(tl, t0: float, t1: float) -> str:
    """Les mots de la voix pendant [t0, t1] (phrases qui chevauchent le plan)."""
    return " ".join(text for a, b, text in tl.lines if b > t0 + 0.2 and a < t1 - 0.2).strip()


def _jpeg(img) -> str:
    buf = io.BytesIO(); img.convert("RGB").save(buf, "JPEG", quality=70)
    return base64.b64encode(buf.getvalue()).decode()


def ask(items: list[tuple[int, object, str]]) -> list[dict]:
    """items : (numéro du plan, image PIL, phrase dite). Renvoie la liste JSON de Gemini, [] si indisponible."""
    key = os.getenv("GEMINI_API_KEY_FRONTIERES") or os.getenv("GEMINI_API_KEY")
    if not key or not items:
        return []
    parts = [{"text": PROMPT}]
    for n, img, text in items:
        parts += [{"text": f"Image {n} — la voix dit : « {text[:400]} »"},
                  {"inline_data": {"mime_type": "image/jpeg", "data": _jpeg(img)}}]
    body = {"contents": [{"parts": parts}], "generationConfig": {"response_mime_type": "application/json", "temperature": 0.1}}
    for model in MODELS:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              params={"key": key}, json=body, timeout=180)
            if r.status_code != 200:
                print(f"   contrôle image / voix : {model} répond {r.status_code}")
                continue
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            out = json.loads(txt)
            return out if isinstance(out, list) else []
        except (requests.RequestException, KeyError, IndexError, ValueError):
            continue
    return []


def _accord(x: dict) -> bool:
    return str(x.get("accord", "")).strip().lower().startswith(("oui", "partiel", "non"))


def _ecrire(ep, res: list[dict]) -> None:
    try:
        (ep / "concordance.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def check(r, tl, frame_of, episode_date: str | None) -> tuple[list[str], list[str]]:
    """(erreurs, avertissements). `frame_of(t)` rend l'image PIL du film à l'instant t (petite taille)."""
    plans = []
    for i, s in enumerate(r.shots):
        if s.get("type", "image") in ("fog", "black", "noir", "mots"):          # « mots » : archive floutée, rien à reconnaître
            continue
        t0, t1 = float(s["t0"]), float(min(s["t1"], tl.dur))
        text = said(tl, t0, t1)
        if text:
            plans.append((i, (t0 + t1) / 2, text))
    requis = r.plan.get("format") == "long" and bool(episode_date) and episode_date >= OBLIGATOIRE_SINCE
    cles = {i: _cle(r.shots[i]) for i, _, _ in plans}
    fait: dict[int, dict] = {}
    if requis:                                   # réponses des lancements précédents, et plans jugés par le réalisateur
        textes = {i: text for i, _, text in plans}
        for x in _deja(r.ep / "concordance.json"):
            i = x.get("plan")
            if i in cles and x.get("dit") == textes[i] and x.get("cle") == cles[i] and _accord(x):
                fait[i] = x
    for n in range(PASSES if requis else 1):
        reste = [p for p in plans if p[0] not in fait]
        if not reste:
            break
        if n:
            time.sleep(ATTENTE)
        for k in range(0, len(reste), BATCH):
            chunk = reste[k:k + BATCH]
            by = {i: (t, text) for i, t, text in chunk}
            for x in ask([(i, frame_of(t), text) for i, t, text in chunk]):
                if isinstance(x, dict) and x.get("plan") in by and _accord(x):
                    i = x["plan"]
                    fait[i] = dict(x, t=by[i][0], dit=by[i][1], cle=cles[i])
    res = [fait[i] for i in sorted(fait)]
    manquants = [i for i, _, _ in plans if i not in fait]
    if requis and manquants:                     # plans à juger, écrits avec leur clé : le réalisateur peut les remplir
        t_de = {i: (t, text) for i, t, text in plans}
        _ecrire(r.ep, res + [{"plan": i, "accord": "", "vu": "", "pourquoi": "", "t": t_de[i][0], "dit": t_de[i][1],
                              "cle": cles[i]} for i in manquants])
        if len(manquants) > (1 - COUVERTURE) * len(plans):
            raise Incomplet(manquants, len(plans))
    if not res:
        return [], ["[concordance] contrôle image / voix indisponible (pas de réponse Gemini) : regarde la planche toi-même"]
    if not (requis and manquants):
        _ecrire(r.ep, res)
    non = [x for x in res if str(x.get("accord", "")).lower().startswith("non")]
    warns = [f"[concordance] plan {x.get('plan')} ({x.get('t') or 0:.0f} s) : la voix dit « {str(x.get('dit'))[:70]} », "
             f"on voit {x.get('vu', '?')} ({x.get('pourquoi', '')})" for x in non]
    part = len(non) / len(res)
    errs = []
    maxi = MAX_NON_LONG if requis else MAX_NON
    if part > maxi and episode_date and episode_date >= SINCE and not (r.plan.get("lint_ok") or {}).get("concordance"):
        errs.append(f"[concordance] {len(non)} plans sur {len(res)} ({part:.0%}) montrent autre chose que ce que dit la "
                    f"voix (au plus {maxi:.0%}) : change l'image de ces plans (une archive de la chose dite), ou "
                    "décale le plan sur la phrase qui en parle, ou réécris la phrase si l'archive n'existe pas ; liste dans concordance.json")
    return errs, warns
