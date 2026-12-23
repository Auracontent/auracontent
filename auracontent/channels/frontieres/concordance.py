"""L'image montre-t-elle ce que dit la voix ? (23/12/2026, demande du créateur : « il dit des choses qu'on ne voit
pas, et l'image montre autre chose »).

Pendant `stills`, chaque plan est regardé par Gemini avec la phrase que la voix dit pendant ce plan (8 plans par
requête : une douzaine de requêtes pour un épisode long). Réponse par plan : « oui » (on voit ce qui est dit),
« partiel » (le lieu ou l'époque, pas la chose dite), « non » (sans rapport). Les « non » s'affichent avec ce que
Gemini voit ; au-delà de 15 % de plans « non », la planche refuse (`[concordance]`, épisodes datés du 24/12/2026 ou
après). Résultat gardé dans `concordance.json`. Sans clé ou sans réponse, rien n'est bloqué.
"""
from __future__ import annotations

import base64
import io
import json
import os

import requests

MODELS = ["gemini-3.8-flash", "gemini-3.1-flash", "gemini-2.5-flash"]
BATCH = 8
MAX_NON = 0.15
SINCE = "2026-12-24"
PROMPT = (
    "Tu contrôles un documentaire d'histoire. Pour chaque image numérotée, la voix off dit la phrase indiquée pendant "
    "que l'image est à l'écran. Dis si l'image MONTRE ce que dit la phrase : « oui » (la personne, l'objet, le lieu ou "
    "l'action dont parle la phrase est visible, ou une archive qui l'illustre directement : portrait, carte du lieu "
    "nommé, objet cité), « partiel » (même lieu, même époque ou même thème, mais pas la chose dite), « non » (sans "
    "rapport, ou contradictoire : la voix parle d'une bataille et on voit un marché). Une étiquette incrustée en bas "
    "de l'image dit ce que c'est. Réponds par un tableau JSON : [{\"plan\": n, \"accord\": \"oui|partiel|non\", "
    "\"vu\": \"ce qu'on voit, 8 mots\", \"pourquoi\": \"10 mots\"}], rien d'autre.")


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
                continue
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            out = json.loads(txt)
            return out if isinstance(out, list) else []
        except (requests.RequestException, KeyError, IndexError, ValueError):
            continue
    return []


def check(r, tl, frame_of, episode_date: str | None) -> tuple[list[str], list[str]]:
    """(erreurs, avertissements). `frame_of(t)` rend l'image PIL du film à l'instant t (petite taille)."""
    plans = []
    for i, s in enumerate(r.shots):
        if s.get("type", "image") in ("fog", "black", "noir"):
            continue
        t0, t1 = float(s["t0"]), float(min(s["t1"], tl.dur))
        text = said(tl, t0, t1)
        if text:
            plans.append((i, (t0 + t1) / 2, text))
    res = []
    for k in range(0, len(plans), BATCH):
        chunk = plans[k:k + BATCH]
        by = {i: (t, text) for i, t, text in chunk}
        for x in ask([(i, frame_of(t), text) for i, t, text in chunk]):
            if isinstance(x, dict) and x.get("plan") in by:
                res.append(dict(x, t=by[x["plan"]][0], dit=by[x["plan"]][1]))
    if not res:
        return [], ["[concordance] contrôle image / voix indisponible (pas de réponse Gemini) : regarde la planche toi-même"]
    try:
        (r.ep / "concordance.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    non = [x for x in res if str(x.get("accord", "")).lower().startswith("non")]
    warns = [f"[concordance] plan {x.get('plan')} ({x.get('t') or 0:.0f} s) : la voix dit « {str(x.get('dit'))[:70]} », "
             f"on voit {x.get('vu', '?')} ({x.get('pourquoi', '')})" for x in non]
    part = len(non) / len(res)
    errs = []
    if part > MAX_NON and episode_date and episode_date >= SINCE and not (r.plan.get("lint_ok") or {}).get("concordance"):
        errs.append(f"[concordance] {len(non)} plans sur {len(res)} ({part:.0%}) montrent autre chose que ce que dit la "
                    f"voix (au plus {MAX_NON:.0%}) : change l'image de ces plans (une archive de la chose dite), ou "
                    "décale le plan sur la phrase qui en parle ; liste dans concordance.json")
    return errs, warns
