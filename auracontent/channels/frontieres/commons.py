"""Téléchargement des archives d'un épisode (Wikimedia Commons, The Met, Library of Congress), avec licence et auteur.

plan.json : "images": {"<clé>": "File:Nom du fichier.jpg" | "met:<numéro>" | "loc:<identifiant>", ...}
(The Met et la Library of Congress : sources.py) ; "films": {"<clé>": "File:Film.webm"} : films.py
Sortie    : img/<clé>.jpg (1920 px de large au plus) et img/credits.json (titre, auteur, licence, page).
Seules les licences libres sont acceptées (domaine public, CC0, CC BY, CC BY-SA).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.parse
from pathlib import Path

import requests

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": f"AuraContent-archive/1.0 ({os.getenv('WIKIMEDIA_CONTACT', 'contact non configuré')})"}
FREE = re.compile(r"public domain|domaine public|^pd|cc0|cc[- ]by|attribution", re.I)
WIDTH = 1920
PAUSE = 1.0                    # entre deux images : Commons limite le débit (HTTP 429 sur la reprise du 12/12)
RETRIES = (5, 15, 40, 90)      # attentes (s) quand Commons répond 429 ou 503 ; Retry-After l'emporte s'il est donné


def _strip(html: str) -> str:
    return re.sub(r"<[^>]+>", "", html or "").strip()


def info(titles: list[str]) -> dict[str, dict]:
    out = {}
    for i in range(0, len(titles), 40):
        r = requests.get(API, headers=UA, timeout=60, params={
            "action": "query", "format": "json", "prop": "imageinfo", "titles": "|".join(titles[i:i + 40]),
            "iiprop": "url|extmetadata|size", "iiurlwidth": WIDTH})
        r.raise_for_status()
        q = r.json()["query"]
        norm = {n["to"]: n["from"] for n in q.get("normalized", [])}
        for p in q["pages"].values():
            if "imageinfo" not in p:
                continue
            ii = p["imageinfo"][0]; md = ii.get("extmetadata", {})
            out[norm.get(p["title"], p["title"])] = {
                "url": ii.get("thumburl") or ii["url"], "page": ii.get("descriptionurl"),
                "width": ii.get("width"), "height": ii.get("height"),
                "license": _strip(md.get("LicenseShortName", {}).get("value", "")),
                "author": re.sub(r"^(.+?)\1$", r"\1", _strip(md.get("Artist", {}).get("value", "")))[:120]}
    return out


def direct_url(title: str) -> str:
    """URL du fichier sans passer par l'API (repli quand l'API refuse : 429)."""
    name = title.split(":", 1)[1].replace(" ", "_")
    h = hashlib.md5(name.encode()).hexdigest()
    q = urllib.parse.quote(name)
    return f"https://upload.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{q}/{WIDTH}px-{q}"


def original_url(title: str) -> str:
    name = title.split(":", 1)[1].replace(" ", "_")
    h = hashlib.md5(name.encode()).hexdigest()
    return f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(name)}"


def fetch(episode: Path) -> dict:
    from . import sources
    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    wanted = {k: (v if v.startswith("File:") or sources.is_external(v) else "File:" + v)
              for k, v in plan.get("images", {}).items()}
    out = episode / "img"; out.mkdir(exist_ok=True)
    try:
        meta = info([t for t in wanted.values() if t.startswith("File:")])
    except requests.RequestException as e:
        print(f"   API Commons indisponible ({e}) : téléchargement direct, licences non vérifiées")
        meta = {}
    refused = {}
    for t in [t for t in wanted.values() if sources.is_external(t)]:
        try:
            meta[t] = sources.info(t)                 # licence vérifiée : NotFree si le document n'est pas libre
        except sources.NotFree as e:
            refused[t] = str(e)
        except requests.RequestException as e:
            refused[t] = f"source indisponible ({type(e).__name__})"
    old = out / "credits.json"
    credits = json.loads(old.read_text(encoding="utf-8")) if old.exists() else {}
    missing = []
    for key, title in wanted.items():
        path = out / f"{key}.jpg"
        if title in refused:
            missing.append(f"{key} ({title}) : {refused[title]}")
            continue
        m = meta.get(title, {})
        if m and not sources.is_external(title) and not FREE.search(m.get("license", "")):
            missing.append(f"{key} ({title}) : licence « {m.get('license')} » non libre")
            continue
        if path.exists() and (credits.get(key) or {}).get("title") not in (None, title):
            # la clé garde son nom mais l'archive a changé (images refaites, Soundiata 23/12/2026 : nouvelles légendes
            # sur les anciennes photos) : l'ancien fichier part, la nouvelle archive est téléchargée
            print(f"   🔁 {key} : {credits[key]['title']} → {title}")
            for f in out.glob(f"{key}.*"):
                if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"):
                    f.unlink(missing_ok=True)
            credits.pop(key, None)
        if not path.exists():
            urls = [m["url"]] if sources.is_external(title) else [
                u for u in (m.get("url"), direct_url(title), original_url(title)) if u]
            _download(key, urls, path)
            time.sleep(PAUSE)
        if not path.exists():
            missing.append(f"{key} ({title}) : téléchargement impossible")
            continue
        if m or key not in credits:
            credits[key] = {"title": title, **{k: m.get(k) for k in ("author", "license", "page")},
                            **({"name": m.get("title")} if sources.is_external(title) else {})}
    from . import films, reconstitutions
    missing += films.fetch(episode, plan, credits)     # films d'archives libres (films.py)
    from . import paroles
    missing += paroles.fetch(episode, plan, credits)   # vraies voix d'archives, libres ou sous licence (paroles.py)
    if plan.get("reconstitutions"):                    # images générées avec leur fiche (reconstitutions.py)
        try:
            reconstitutions.generate(episode, plan)
        except reconstitutions.Indisponible as e:
            missing.append(f"{e} : remplace ces plans par des archives, ou relance plus tard")
    (out / "credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")
    for line in missing:
        print("   ⚠️ " + line)
    print(f"   archives : {len([k for k in credits if not k.startswith(('film:', 'parole:'))])}/{len(wanted)} images")
    if missing:
        raise RuntimeError("archives manquantes : " + "; ".join(missing))
    return credits


def _download(key: str, urls: list[str], path: Path) -> bool:
    """Télécharge la première adresse qui répond. Sur un 429/503 (débit limité), attend puis réessaie la même
    adresse (RETRIES), au lieu d'abandonner l'épisode."""
    for url in urls:
        host = url.split("/")[2]
        for wait in (*RETRIES, None):
            try:
                r = requests.get(url, headers=UA, timeout=120)
            except requests.RequestException as e:
                print(f"   {key} : {type(e).__name__} sur {host}, adresse suivante")
                break
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
                _save_jpeg(r.content, path)
                return True
            if r.status_code in (429, 503) and wait is not None:
                ra = r.headers.get("Retry-After", "")
                delay = min(180, int(ra)) if ra.isdigit() else wait
                print(f"   {key} : HTTP {r.status_code} sur {host}, nouvel essai dans {delay} s")
                time.sleep(delay)
                continue
            print(f"   {key} : HTTP {r.status_code} sur {host}")
            break
    return False


def _save_jpeg(data: bytes, path: Path) -> None:
    import io

    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGB")
    if im.width > WIDTH:
        im = im.resize((WIDTH, int(im.height * WIDTH / im.width)), Image.LANCZOS)
    im.save(path, quality=92)
