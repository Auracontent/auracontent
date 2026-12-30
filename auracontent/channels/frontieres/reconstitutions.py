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

Style réaliste (30/12/2026, demande du créateur ; épisodes longs « images variées » seulement) : `"style": "realiste"` dans la
fiche. Scène filmée d'aujourd'hui, en couleurs sourdes, jamais une fausse archive : l'archive est en noir et blanc, la
reconstitution en couleur avec « RECONSTITUTION · IMAGE IA » à l'écran. Objets, lieux, mains, silhouettes ; ni visage, ni personne
réelle, ni violence. `"style": "encre"` : dessin au fusain (XXe siècle, personnages de dos). Sans clé : gravure.
Dans ces épisodes, une fiche sans `seed` donne 3 tirages et la planche `build/reconstitutions.jpg` : le réalisateur écrit
dans la fiche le `seed` du plus juste.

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
import re
import shutil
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
# style réaliste : modèle plus fidèle, en vrai 16:9, libre pour un usage commercial (Apache-2.0) ; ~210 neurons par image
MODEL_REALISTE = "@cf/black-forest-labs/flux-2-klein-4b"
LICENCE_REALISTE = "FLUX.2 [klein] 4B, Black Forest Labs, Apache-2.0"
TAILLE_REALISTE = (1920, 1088)
STYLES = {
    "gravure": STYLE,
    "encre": ("charcoal and ink wash drawing on rough paper, expressive hand-drawn strokes, deep blacks, documentary "
              "illustration, respectful depiction, no text, no letters, no watermark, not a photograph"),
    "realiste": ("modern documentary re-enactment, realistic, natural light, shallow depth of field, muted natural colours, "
                 "accurate period objects, no text, no letters, no logo, no watermark"),
}
# style réaliste : ce qui en ferait une fausse archive, et ce qu'on ne fabrique jamais
FAUX_WORDS = ("archive", "archival", "vintage", "newsreel", "old photo", "historical photo", "press photo", "black and white",
              "monochrome", "sepia", "film grain", "grainy", "footage")
INTERDITS_REALISTE = ("portrait", "face", "close-up of a man", "close-up of a woman", "corpse", "dead body", "bodies", "blood", "execution",
                      "hanging", "lynching", "massacre", "torture", "slave", "slaves", "battle", "riot", "crowd", "child", "children")
# personne demandée dans le prompt : jamais de visage ; sinon la scène est vide (essai du 29/12 : des gens s'y ajoutaient)
HUMAIN = re.compile(r"\b(man|woman|men|women|person|people|hands?|silhouettes?|figures?|soldiers?|officers?|worker?s?|driver|clerk|speaker)\b", re.I)
AVEC, SANS = ("the person seen only from behind, in silhouette or as hands, no recognizable face",
              "empty scene without anyone, nobody, no people, no hands")
TIRAGES, FICHES_MAX = 3, 12       # 36 images réalistes = ~7 500 des 10 000 neurons gratuits du jour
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
    if style_of(fiche) == "realiste":
        p += ", " + (AVEC if HUMAIN.search(p) else SANS)
    return f"{p}. {STYLES[style_of(fiche)]}"[:2048]


def style_of(fiche: dict) -> str:
    s = fiche.get("style") or "gravure"
    return s if s in STYLES else "gravure"          # style inconnu : refusé par lint.py


def model_of(fiche: dict, choix: bool = False) -> tuple[str, str]:
    """Avec choix du tirage, le modèle qui suit la graine : le même « seed » redonne la même image."""
    return (MODEL_REALISTE, LICENCE_REALISTE) if choix or style_of(fiche) == "realiste" else (MODEL, LICENCE)


def seed_for(key: str, fiche: dict) -> int:
    if "seed" in fiche:
        return int(fiche["seed"])
    return int(hashlib.sha1(key.encode()).hexdigest()[:7], 16)


def generate_one(prompt: str, seed: int, timeout: int = 120, model: str = MODEL,
                 taille: tuple[int, int] = TAILLE_REALISTE) -> bytes:
    """Une image (octets JPEG) ; Indisponible si Cloudflare refuse ou ne répond pas."""
    acc, tok = _secrets()
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}"
    if model == MODEL_REALISTE:                  # ce modèle attend un formulaire, pas du JSON
        w, h = taille
        corps = {"files": {k: (None, str(v)) for k, v in
                           {"prompt": prompt, "width": w, "height": h, "seed": seed}.items()}}
    else:
        corps = {"json": {"prompt": prompt, "steps": STEPS}}     # il refuse « seed » (HTTP 400, essai du 29/12/2026)
    for wait in (5, 20, None):
        try:
            r = requests.post(url, headers={"Authorization": f"Bearer {tok}"},
                              timeout=timeout, **corps)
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


def _planche(rows: list[tuple[str, list[tuple[int, Path]]]], out: Path) -> None:
    """Les tirages de chaque fiche côte à côte, avec leur graine : le réalisateur choisit en regardant."""
    from PIL import Image, ImageDraw, ImageFont
    w, h, tete = 620, 349, 34
    im = Image.new("RGB", (w * TIRAGES, (h + tete) * len(rows)), (18, 18, 18)); d = ImageDraw.Draw(im)
    f = ImageFont.load_default(20)
    for j, (key, tirages) in enumerate(rows):
        for i, (seed, p) in enumerate(tirages):
            t = Image.open(p).convert("RGB"); t.thumbnail((w - 6, h))
            im.paste(t, (i * w, j * (h + tete) + tete)); d.text((i * w + 8, j * (h + tete) + 5), f'{key}   "seed": {seed}', font=f, fill="white")
    im.save(out, quality=88)


def _choix(episode: Path, plan: dict) -> bool:
    """Épisode long « images variées » : trois tirages par fiche sans graine."""
    from . import documentaire
    from .timeline import date_of
    d = date_of(episode)
    return documentaire.concerne(plan, d) and documentaire.varie(plan, d)


def generate(episode: Path, plan: dict | None = None, force: bool = False) -> dict:
    """Génère les reconstitutions de plan.json qui manquent dans img/. Retourne le registre (img/reconstitutions.json).
    Lève Indisponible si une image manque encore à la fin."""
    plan = plan or json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    wanted = plan.get("reconstitutions") or {}
    out = episode / "img"; out.mkdir(exist_ok=True)
    reg_f = out / "reconstitutions.json"
    reg = json.loads(reg_f.read_text(encoding="utf-8")) if reg_f.exists() else {}
    missing = []
    choix, planche = _choix(episode, plan), []
    cache = episode / "build" / "reconstitutions"
    for key, fiche in wanted.items():
        path = out / f"{key}.jpg"
        prompt, seed = full_prompt(fiche), seed_for(key, fiche)
        model, licence = model_of(fiche, choix)
        same = reg.get(key, {}).get("prompt") == prompt and reg.get(key, {}).get("seed") == seed
        sig = hashlib.sha1(prompt.encode()).hexdigest()[:8]
        garde = lambda s, k=key, g=sig: cache / f"{k}-{g}-{s}.jpg"      # noqa: E731
        if path.exists() and same and not force:
            continue
        try:
            if choix:
                cache.mkdir(parents=True, exist_ok=True)
                seeds = [seed] if "seed" in fiche else [seed + i for i in range(TIRAGES)]
                for s in seeds:
                    if force or not garde(s).exists():
                        _save(generate_one(prompt, s, model=model), garde(s))
                shutil.copy(garde(seed), path)
                if len(seeds) > 1:
                    planche.append((key, [(s, garde(s)) for s in seeds]))
            else:
                _save(generate_one(prompt, seed, model=model), path)
        except Indisponible as e:
            missing.append(f"{key} : {e}")
            continue
        reg[key] = {"sujet": fiche.get("sujet", ""), "model": model, "licence": licence, "prompt": prompt,
                    "seed": seed, "date": datetime.date.today().isoformat()}
        print(f"   reconstitution « {key} » générée ({fiche.get('sujet', '')})")
    if planche:
        _planche(planche, episode / "build" / "reconstitutions.jpg")
        print(f"   {len(planche)} reconstitution(s) à choisir : regarde build/reconstitutions.jpg, puis écris dans chaque fiche "
              "le \"seed\" du tirage le plus juste et relance fetch")
    for key in list(reg):
        if key not in wanted:
            del reg[key]
    reg_f.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    if missing:
        raise Indisponible("reconstitutions manquantes : " + "; ".join(missing))
    return reg
