"""Sources libres en plus (23/12/2026) : plus d'archives pour chaque épisode, quel que soit le sujet.

  "si:<id>"      Smithsonian Open Access (dont le Musée national d'art africain et les photos d'Eliot Elisofon) :
                 seulement les fiches marquées CC0, images en haute définition. Clé gratuite api.data.gov
                 (SMITHSONIAN_API_KEY ; sans clé : DEMO_KEY, quelques requêtes par heure).
  "flickr:<id>"  Flickr, dont Flickr Commons (Archives nationales britanniques, « Africa Through a Lens ») :
                 seulement « No known copyright restrictions », « United States Government Work », CC0, marque du
                 domaine public, CC BY, CC BY-SA. Clé gratuite FLICKR_API_KEY.
  "nara:<naId>"  Archives nationales américaines (NARA) : photos, films (USIA, actualités, films de la
                 Maison-Blanche : visites des dirigeants africains) et sons, seulement « Unrestricted » (œuvres du
                 gouvernement fédéral, domaine public). Clé gratuite NARA_API_KEY.
Voice of America : ce que VOA a produit elle-même est dans le domaine public (voanews.com, conditions d'utilisation) ;
on le prend sur Commons, où ses fichiers portent la licence « PD-USGov-VOA » (recherche « Voice of America »).
Jamais ce que VOA diffuse sous licence d'agence (AP, AFP, Reuters) : refusé par la licence du fichier.

Chaque fonction `*_info` rend {url, page, license, author, title, mediatype, height, width, duration, derivatives,
text} ; NotFree (images) ou {} (films) si le document n'est pas libre. Tout est vérifié au téléchargement.
"""
from __future__ import annotations

import os
import re

import requests

from .commons import UA

SI = "https://api.si.edu/openaccess/api/v1.0"
FLICKR = "https://api.flickr.com/services/rest/"
NARA = "https://catalog.archives.gov/api/v2"
# licences Flickr libres pour une chaîne monétisée (flickr.photos.licenses.getInfo)
FLICKR_FREE = {"4": "CC BY 2.0", "5": "CC BY-SA 2.0", "7": "No known copyright restrictions (Flickr Commons)",
               "8": "United States Government Work", "9": "CC0", "10": "Public Domain Mark"}


class NotFree(RuntimeError):
    """Document non libre, ou source sans clé."""


def _key(env: str, default: str | None = None) -> str:
    k = os.getenv(env) or default
    if not k:
        raise NotFree(f"{env} absente (clé gratuite) : source ignorée")
    return k


# ---------- Smithsonian ----------
def _si_media(row: dict) -> tuple[str | None, bool]:
    c = row.get("content") or {}
    dnr = c.get("descriptiveNonRepeating") or {}
    cc0 = str((dnr.get("metadata_usage") or {}).get("access", "")).upper() == "CC0"
    best = None
    for m in (dnr.get("online_media") or {}).get("media") or []:
        if m.get("type") not in ("Images", "Screen Image", None) and not str(m.get("content", "")).startswith("http"):
            continue
        if str((m.get("usage") or {}).get("access", "CC0")).upper() != "CC0":
            continue
        best = best or m.get("content")
    return best, cc0


def si_info(ident: str) -> dict:
    r = requests.get(f"{SI}/content/{ident}", params={"api_key": _key("SMITHSONIAN_API_KEY", "DEMO_KEY")},
                     headers=UA, timeout=60)
    r.raise_for_status()
    row = r.json().get("response") or {}
    url, cc0 = _si_media(row)
    if not cc0 or not url:
        raise NotFree(f"Smithsonian {ident} : pas en CC0 ou sans image")
    dnr = (row.get("content") or {}).get("descriptiveNonRepeating") or {}
    return {"url": url + ("&max=4000" if "deliveryService" in url and "max=" not in url else ""),
            "page": dnr.get("record_link") or f"https://collections.si.edu/search/detail/{ident}",
            "license": "CC0 (Smithsonian Open Access)", "author": dnr.get("data_source") or "Smithsonian Institution",
            "title": row.get("title", "")}


def search_si(q: str, n: int) -> list[dict]:
    r = requests.get(f"{SI}/search", headers=UA, timeout=60, params={
        "q": f"{q} AND online_media_type:Images", "rows": n * 3, "api_key": _key("SMITHSONIAN_API_KEY", "DEMO_KEY")})
    r.raise_for_status()
    out = []
    for row in (r.json().get("response") or {}).get("rows") or []:
        url, cc0 = _si_media(row)
        if not url:
            continue
        out.append({"source": "Smithsonian", "id": f"si:{row.get('id')}", "title": row.get("title", ""),
                    "license": "CC0" if cc0 else "non libre", "free": cc0, "preview": url + "&max=400"})
        if len(out) >= n:
            break
    return out


# ---------- Flickr (dont Flickr Commons) ----------
def _flickr(method: str, **params) -> dict:
    r = requests.get(FLICKR, headers=UA, timeout=60, params={"method": method, "api_key": _key("FLICKR_API_KEY"),
                                                              "format": "json", "nojsoncallback": 1, **params})
    r.raise_for_status()
    d = r.json()
    if d.get("stat") != "ok":
        raise NotFree(f"Flickr : {d.get('message', 'erreur')}")
    return d


def flickr_info(ident: str) -> dict:
    p = _flickr("flickr.photos.getInfo", photo_id=ident)["photo"]
    lic = str(p.get("license"))
    if lic not in FLICKR_FREE:
        raise NotFree(f"Flickr {ident} : licence n°{lic} non libre pour une chaîne monétisée")
    sizes = _flickr("flickr.photos.getSizes", photo_id=ident)["sizes"]["size"]
    best = max(sizes, key=lambda s: int(s.get("width") or 0) * int(s.get("height") or 0))
    owner = p.get("owner") or {}
    return {"url": best["source"], "page": f"https://www.flickr.com/photos/{owner.get('nsid')}/{ident}",
            "license": FLICKR_FREE[lic], "author": (owner.get("realname") or owner.get("username") or "Flickr")[:120],
            "title": (p.get("title") or {}).get("_content", "")}


def search_flickr(q: str, n: int) -> list[dict]:
    d = _flickr("flickr.photos.search", text=q, license=",".join(FLICKR_FREE), sort="relevance", per_page=n,
                content_type=1, media="photos", extras="license,owner_name,url_l,o_dims")
    return [{"source": "Flickr", "id": f"flickr:{p['id']}", "title": f"{p.get('title', '')} ({p.get('ownername', '')})",
             "license": FLICKR_FREE.get(str(p.get("license")), "non libre"), "free": str(p.get("license")) in FLICKR_FREE,
             "preview": p.get("url_l")} for p in d["photos"]["photo"]]


# ---------- Archives nationales américaines (NARA) ----------
def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def _nara(params: dict) -> list[dict]:
    r = requests.get(f"{NARA}/records/search", headers={**UA, "x-api-key": _key("NARA_API_KEY")}, timeout=60,
                     params=params)
    r.raise_for_status()
    hits = ((r.json().get("body") or {}).get("hits") or {}).get("hits") or []
    return [((h.get("_source") or {}).get("record") or h.get("_source") or {}) for h in hits]


def _nara_free(rec: dict) -> bool:
    use = " ".join(str(d.get("status", "")) for d in _walk(rec.get("useRestriction") or {}))
    acc = " ".join(str(d.get("status", "")) for d in _walk(rec.get("accessRestriction") or {}))
    return "unrestricted" in use.lower() and "restricted" not in acc.lower().replace("unrestricted", "")


def _nara_objects(rec: dict, kind: str) -> list[dict]:
    want = {"image": ("image/", ".jpg", ".jpeg", ".tif", ".png"), "video": ("video/", ".mp4", ".mov", ".m4v"),
            "audio": ("audio/", ".mp3", ".wav")}[kind]
    out = []
    for d in _walk(rec.get("digitalObjects") or []):
        url, typ = d.get("objectUrl") or "", str(d.get("objectType") or d.get("objectFileType") or "").lower()
        if url and (typ.startswith(want[0]) or url.lower().endswith(want[1:])):
            out.append(d)
    return out


def nara_info(ident: str, kind: str = "image") -> dict:
    recs = _nara({"naId": ident})
    if not recs:
        raise NotFree(f"NARA {ident} : notice introuvable")
    rec = recs[0]
    if not _nara_free(rec):
        raise NotFree(f"NARA {ident} : réutilisation restreinte")
    objs = _nara_objects(rec, kind)
    if not objs:
        raise NotFree(f"NARA {ident} : pas de fichier {kind} téléchargeable")
    objs.sort(key=lambda d: -int(d.get("objectFileSize") or 0))
    return {"url": objs[0]["objectUrl"], "page": f"https://catalog.archives.gov/id/{ident}",
            "license": "Public domain (U.S. National Archives, Unrestricted)", "author": "U.S. National Archives",
            "title": str(rec.get("title", "")), "mediatype": kind.upper(), "height": None, "width": None,
            "duration": None, "size": int(objs[0].get("objectFileSize") or 0) or None, "derivatives": [],
            "text": " ".join([ident, str(rec.get("title", "")), str(rec.get("scopeAndContentNote", ""))])}


def search_nara(q: str, n: int, kind: str = "image") -> list[dict]:
    typ = {"image": "Photographs and other Graphic Materials", "video": "Moving Images", "audio": "Sound Recordings"}[kind]
    out = []
    for rec in _nara({"q": q, "rows": n * 3, "availableOnline": "true", "typeOfMaterials": typ}):
        if not _nara_objects(rec, kind):
            continue
        ok = _nara_free(rec)
        out.append({"source": f"NARA ({kind})", "id": f"nara:{rec.get('naId')}", "title": str(rec.get("title", ""))[:140],
                    "license": "Unrestricted (domaine public)" if ok else "restreint", "free": ok,
                    "preview": f"https://catalog.archives.gov/id/{rec.get('naId')}", "detail": str(rec.get("productionDates", ""))[:40]})
        if len(out) >= n:
            break
    return out


VOA = re.compile(r"voice of america|\bVOA\b|PD-USGov-VOA", re.I)


def search_images(q: str, n: int) -> list[dict]:
    """Smithsonian, Flickr, NARA : chaque source manquante (clé absente, panne) est passée, jamais bloquante."""
    out = []
    for fn in (search_si, search_flickr, search_nara):
        try:
            out += fn(q, n)
        except (requests.RequestException, NotFree, KeyError, ValueError) as e:
            print(f"   {fn.__name__} indisponible : {str(e)[:90] or type(e).__name__}")
    return out
