"""Reconstitutions générées (docs/frontieres.md, « Images : archives et reconstitutions ») : quand aucune archive ne
montre ce que dit la voix (le palais d'Abomey en feu, Soundiata à Kirina), une image est générée par Cloudflare
Workers AI (modèle FLUX.1 schnell, licence Apache-2.0 : usage commercial permis), à partir de sa fiche.

plan.json :
  "reconstitutions": {
    "<clé>": {
      "sujet": "Le palais d'Abomey en feu, nuit du 16 au 17 novembre 1892",
      "prompt": "royal palace compound of Abomey burning at night, long earthen walls of red laterite ...",
      "connu": "ce que disent les sources (matériaux, architecture, vêtements, date)",
      "invente": "ce qui est imaginé (angle, lumière, foule, détails non attestés)",
      "sources": ["https://whc.unesco.org/fr/list/323/", "Garcia, Le royaume du Dahomey face à la pénétration coloniale"],
      "personnage": "Béhanzin" (facultatif : une personne réelle sans portrait authentique ; montrée de dos ou dans l'ombre),
      "seed": 7 (facultatif : changer pour un autre tirage)
    }
  }
  plan : {"type": "reconstitution", "image": "<clé>", "keys": [...], "fx": {...}} ; le rendu ajoute l'étiquette
  « RECONSTITUTION » tant que l'image est à l'écran.

Sortie : img/<clé>.jpg et img/reconstitutions.json (modèle, prompt envoyé, graine, date ; repris dans la description).
Le style est imposé (gravure ou peinture d'histoire, jamais une photo) : le modèle rapide rate les visages et les
détails, et une reconstitution ne doit jamais pouvoir passer pour une photographie d'archive.

Secrets : CLOUDFLARE_ACCOUNT_ID et CLOUDFLARE_API_TOKEN (jeton avec la permission « Workers AI »). Quota gratuit :
10 000 neurons par jour, environ 100 images de ce modèle à 8 étapes.
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import io
import json
import os
import time
from pathlib import Path

import requests

MODEL = "@cf/black-forest-labs/flux-1-schnell"
LICENCE = "FLUX.1 [schnell], Black Forest Labs, Apache-2.0"
STEPS = 8                      # maximum du modèle : plus net que les 4 étapes par défaut
WIDTH = 1920
STYLE = ("19th-century engraving style historical illustration, fine cross-hatching, hand-drawn ink lines, muted "
         "earth tones of ochre, laterite red and sepia, documentary history painting, respectful depiction, "
         "no text, no letters, no watermark, not a photograph")
# mots qui pousseraient vers une fausse photo d'archive : refusés dans le prompt (lint)
PHOTO_WORDS = ("photo", "photograph", "photorealistic", "realistic", "hyperrealistic", "8k", "dslr", "camera",
               "cinematic still", "film still")
FIELDS = ("sujet", "prompt", "connu", "invente", "sources")


class Indisponible(RuntimeError):
    """Cloudflare ne répond pas, quota épuisé ou secrets absents : le réalisateur remplace le plan par une archive."""


def _secrets() -> tuple[str, str]:
    acc = os.environ.get("CLOUDFLARE_ACCOUNT_ID") or os.environ.get("CF_ACCOUNT_ID") or ""
    tok = os.environ.get("CLOUDFLARE_API_TOKEN") or os.environ.get("CF_API_TOKEN") or ""
    if not acc or not tok:
        raise Indisponible("secrets CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN absents")
    return acc, tok


def full_prompt(fiche: dict) -> str:
    p = fiche["prompt"].strip().rstrip(".")
    if fiche.get("personnage"):                  # personne réelle sans portrait : jamais un visage inventé en gros plan
        p += ", the person seen from behind or in silhouette, face in shadow, no close-up portrait"
    return f"{p}. {STYLE}"[:2048]


def seed_for(key: str, fiche: dict) -> int:
    if "seed" in fiche:
        return int(fiche["seed"])
    return int(hashlib.sha1(key.encode()).hexdigest()[:7], 16)


def generate_one(prompt: str, seed: int, timeout: int = 120) -> bytes:
    """Une image (octets JPEG) ; Indisponible si Cloudflare refuse ou ne répond pas."""
    acc, tok = _secrets()
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{MODEL}"
    for wait in (5, 20, None):
        try:
            r = requests.post(url, headers={"Authorization": f"Bearer {tok}"},
                              json={"prompt": prompt, "steps": STEPS, "seed": seed}, timeout=timeout)
        except requests.RequestException as e:
            if wait is None:
                raise Indisponible(f"Cloudflare injoignable ({type(e).__name__})") from e
            time.sleep(wait); continue
        if r.status_code == 200:
            data = r.json()
            img = (data.get("result") or {}).get("image") if isinstance(data, dict) else None
            if img:
                return base64.b64decode(img)
            raise Indisponible(f"réponse sans image : {str(data)[:200]}")
        if r.status_code in (429, 500, 502, 503) and wait is not None:
            time.sleep(wait); continue
        hint = " (le jeton a-t-il la permission « Workers AI » ?)" if r.status_code in (401, 403) else ""
        hint = " (quota gratuit du jour épuisé ?)" if r.status_code == 429 else hint
        raise Indisponible(f"Cloudflare HTTP {r.status_code}{hint} : {r.text[:200]}")
    raise Indisponible("Cloudflare : aucune réponse")


def _save(data: bytes, path: Path) -> None:
    from PIL import Image, ImageFilter
    im = Image.open(io.BytesIO(data)).convert("RGB")
    if im.width < WIDTH:                         # 1024 px carrés : agrandis avec un léger piqué (le grain du rendu fait le reste)
        im = im.resize((WIDTH, int(im.height * WIDTH / im.width)), Image.LANCZOS)
        im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))
    im.save(path, quality=92)


def generate(episode: Path, plan: dict | None = None, force: bool = False) -> dict:
    """Génère les reconstitutions de plan.json qui manquent dans img/. Retourne le registre (img/reconstitutions.json).
    Lève Indisponible si une image manque encore à la fin."""
    plan = plan or json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    wanted = plan.get("reconstitutions") or {}
    out = episode / "img"; out.mkdir(exist_ok=True)
    reg_f = out / "reconstitutions.json"
    reg = json.loads(reg_f.read_text(encoding="utf-8")) if reg_f.exists() else {}
    missing = []
    for key, fiche in wanted.items():
        path = out / f"{key}.jpg"
        prompt, seed = full_prompt(fiche), seed_for(key, fiche)
        same = reg.get(key, {}).get("prompt") == prompt and reg.get(key, {}).get("seed") == seed
        if path.exists() and same and not force:
            continue
        try:
            _save(generate_one(prompt, seed), path)
        except Indisponible as e:
            missing.append(f"{key} : {e}")
            continue
        reg[key] = {"sujet": fiche.get("sujet", ""), "model": MODEL, "licence": LICENCE, "prompt": prompt,
                    "seed": seed, "date": datetime.date.today().isoformat()}
        print(f"   reconstitution « {key} » générée ({fiche.get('sujet', '')})")
    for key in list(reg):
        if key not in wanted:
            del reg[key]
    reg_f.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    if missing:
        raise Indisponible("reconstitutions manquantes : " + "; ".join(missing))
    return reg
