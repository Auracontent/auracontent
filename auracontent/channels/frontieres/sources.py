"""Autres sources d'archives libres que Wikimedia Commons, utilisables sur une chaîne monétisée.

Dans plan.json, "images" accepte, à côté de "File:…" (Commons) :
  "met:<numéro>"   The Metropolitan Museum of Art (New York), Open Access : œuvres du domaine public sous CC0,
                   usage libre et sans restriction. Riche en art africain (sculptures, objets royaux, bronzes).
  "loc:<identifiant>"  Library of Congress (Washington) : seulement les documents sans restriction connue
                   (« No known restrictions », domaine public) ; photos, gravures, cartes anciennes.
  "cma:<numéro>"   Cleveland Museum of Art, Open Access : seulement les œuvres marquées CC0 ; très riche en art
                   africain (objets royaux, textiles, sculptures), sans clé d'API.
  "aic:<numéro>"   Art Institute of Chicago : seulement les œuvres du domaine public (images CC0), sans clé d'API.
La licence est vérifiée à chaque téléchargement : un document qui n'est pas libre est refusé.

Pas de Gallica (BnF) : la BnF fait payer toute utilisation commerciale, même d'un document du domaine public.

Chercher dans les cinq sources d'un coup (pour le réalisateur) :
    uv run python -m auracontent.channels.frontieres.sources "Dahomey" [--n 8]
Vraies voix d'archives libres (Commons, contrôlées par paroles.py) :
    uv run python -m auracontent.channels.frontieres.sources "Haile Selassie" --paroles
Films d'archives libres (Commons, contrôlés par films.py) :
    uv run python -m auracontent.channels.frontieres.sources "Dahomey" --films
"""
from __future__ import annotations

import argparse
import re

import requests

from .commons import API as COMMONS_API
from .commons import FREE as COMMONS_FREE
from .commons import UA

MET = "https://collectionapi.metmuseum.org/public/collection/v1"
LOC = "https://www.loc.gov"
CMA = "https://openaccess-api.clevelandart.org/api/artworks"
AIC = "https://api.artic.edu/api/v1/artworks"
AIC_IIIF = "https://www.artic.edu/iiif/2"
LOC_FREE = re.compile(r"no known restrictions|no known copyright|public domain|domaine public|free to use", re.I)


class NotFree(RuntimeError):
    """Le document n'est pas libre pour un usage commercial."""


def is_external(title: str) -> bool:
    return title.split(":", 1)[0] in ("met", "loc", "cma", "aic", "si", "flickr", "nara")


def met_info(object_id: str) -> dict:
    r = requests.get(f"{MET}/objects/{object_id}", headers=UA, timeout=60)
    r.raise_for_status()
    o = r.json()
    if not o.get("isPublicDomain"):
        raise NotFree(f"The Met n°{object_id} n'est pas en Open Access (domaine public)")
    url = o.get("primaryImage") or o.get("primaryImageSmall")
    if not url:
        raise NotFree(f"The Met n°{object_id} n'a pas d'image téléchargeable")
    who = o.get("artistDisplayName") or o.get("culture") or "The Metropolitan Museum of Art"
    return {"url": url, "page": o.get("objectURL") or f"https://www.metmuseum.org/art/collection/search/{object_id}",
            "license": "CC0 (The Met Open Access)", "author": who[:120],
            "title": f"{o.get('title', '')} ({o.get('objectDate', '')})".strip()}


def _strings(x) -> list[str]:
    if isinstance(x, str):
        return [x]
    if isinstance(x, list):
        return [s for v in x for s in _strings(v)]
    return []


def loc_info(item_id: str) -> dict:
    item_id = item_id.strip("/").split("/")[-1]
    r = requests.get(f"{LOC}/item/{item_id}/", params={"fo": "json"}, headers=UA, timeout=60)
    r.raise_for_status()
    d = r.json()
    item = d.get("item", {})
    rights = " ".join(_strings(item.get("rights_advisory")) + _strings(item.get("rights")) + _strings(d.get("rights")))
    if not LOC_FREE.search(rights):
        raise NotFree(f"Library of Congress {item_id} : droits non libres ou inconnus (« {rights[:120] or 'aucune mention'} »)")
    urls = [u.split("#")[0] for u in _strings(item.get("image_url")) + _strings(d.get("image_url")) if u.startswith("http")]
    if not urls:
        raise NotFree(f"Library of Congress {item_id} : pas d'image")
    who = ", ".join(_strings(item.get("contributor_names"))[:2]) or "Library of Congress"
    return {"url": urls[-1], "page": f"{LOC}/item/{item_id}/", "license": "Library of Congress : " + rights[:80],
            "author": who[:120], "title": item.get("title", "")}


def cma_info(object_id: str) -> dict:
    r = requests.get(f"{CMA}/{object_id}", headers=UA, timeout=60)
    r.raise_for_status()
    o = r.json().get("data") or {}
    if str(o.get("share_license_status", "")).upper() != "CC0":
        raise NotFree(f"Cleveland Museum of Art n°{object_id} n'est pas en CC0 (« {o.get('share_license_status')} »)")
    imgs = o.get("images") or {}
    url = next((imgs[k]["url"] for k in ("print", "full", "web") if (imgs.get(k) or {}).get("url")), None)
    if not url:
        raise NotFree(f"Cleveland Museum of Art n°{object_id} n'a pas d'image téléchargeable")
    who = (o.get("culture") or [None])[0] if isinstance(o.get("culture"), list) else o.get("culture")
    return {"url": url, "page": o.get("url") or f"https://www.clevelandart.org/art/{o.get('accession_number', '')}",
            "license": "CC0 (Cleveland Museum of Art Open Access)", "author": (who or "Cleveland Museum of Art")[:120],
            "title": f"{o.get('title', '')} ({o.get('creation_date', '')})".strip()}


def aic_info(object_id: str) -> dict:
    r = requests.get(f"{AIC}/{object_id}", params={
        "fields": "id,title,image_id,is_public_domain,date_display,place_of_origin,artist_display"}, headers=UA, timeout=60)
    r.raise_for_status()
    o = r.json().get("data") or {}
    if not o.get("is_public_domain"):
        raise NotFree(f"Art Institute of Chicago n°{object_id} n'est pas dans le domaine public")
    if not o.get("image_id"):
        raise NotFree(f"Art Institute of Chicago n°{object_id} n'a pas d'image")
    who = o.get("place_of_origin") or (o.get("artist_display") or "").split("\n")[0] or "Art Institute of Chicago"
    return {"url": f"{AIC_IIIF}/{o['image_id']}/full/1686,/0/default.jpg",
            "page": f"https://www.artic.edu/artworks/{object_id}", "license": "CC0 (Art Institute of Chicago, domaine public)",
            "author": who[:120], "title": f"{o.get('title', '')} ({o.get('date_display', '')})".strip()}


def info(title: str) -> dict:
    """Métadonnées d'un document « met:… », « loc:… », « cma:… » ou « aic:… » (NotFree si non libre)."""
    from . import sources_plus as P
    kind, ident = title.split(":", 1)
    fn = {"met": met_info, "loc": loc_info, "cma": cma_info, "aic": aic_info, "si": P.si_info,
          "flickr": P.flickr_info, "nara": P.nara_info}[kind]
    try:
        return fn(ident.strip())
    except P.NotFree as e:            # même refus que les autres sources
        raise NotFree(str(e)) from e


# ---------- recherche ----------
def search_commons(q: str, n: int) -> list[dict]:
    r = requests.get(COMMONS_API, headers=UA, timeout=60, params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{q} filetype:bitmap",
        "gsrnamespace": 6, "gsrlimit": n, "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 400})
    r.raise_for_status()
    out = []
    for p in (r.json().get("query", {}).get("pages") or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        lic = re.sub(r"<[^>]+>", "", ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", ""))
        out.append({"source": "Commons", "id": p["title"], "title": p["title"][5:], "license": lic,
                    "free": bool(COMMONS_FREE.search(lic)), "preview": ii.get("thumburl")})
    return out


def search_met(q: str, n: int) -> list[dict]:
    r = requests.get(f"{MET}/search", params={"q": q, "hasImages": "true"}, headers=UA, timeout=60)
    r.raise_for_status()
    out = []
    for oid in (r.json().get("objectIDs") or [])[: n * 3]:
        try:
            m = met_info(str(oid))
        except (NotFree, requests.RequestException):
            continue
        out.append({"source": "The Met", "id": f"met:{oid}", "title": m["title"], "license": m["license"], "free": True,
                    "preview": m["url"]})
        if len(out) >= n:
            break
    return out


def search_loc(q: str, n: int) -> list[dict]:
    r = requests.get(f"{LOC}/photos/", params={"q": q, "fo": "json", "c": n * 2}, headers=UA, timeout=60)
    r.raise_for_status()
    out = []
    for it in r.json().get("results", []):
        ident = (it.get("id") or "").rstrip("/").split("/")[-1]
        rights = " ".join(_strings(it.get("rights_advisory")) + _strings(it.get("rights")))
        imgs = [u.split("#")[0] for u in _strings(it.get("image_url")) if u.startswith("http")]
        if not ident or not imgs:
            continue
        out.append({"source": "Library of Congress", "id": f"loc:{ident}", "title": it.get("title", ""),
                    "license": rights[:80] or "à vérifier", "free": bool(LOC_FREE.search(rights)), "preview": imgs[0]})
        if len(out) >= n:
            break
    return out


def search_cma(q: str, n: int) -> list[dict]:
    r = requests.get(CMA, params={"q": q, "cc0": 1, "has_image": 1, "limit": n}, headers=UA, timeout=60)
    r.raise_for_status()
    out = []
    for o in r.json().get("data") or []:
        url = ((o.get("images") or {}).get("web") or {}).get("url")
        if not url:
            continue
        out.append({"source": "Cleveland Museum of Art", "id": f"cma:{o['id']}",
                    "title": f"{o.get('title', '')} ({o.get('creation_date', '')}, {', '.join(o.get('culture') or [])})",
                    "license": o.get("share_license_status", ""), "free": str(o.get("share_license_status")).upper() == "CC0",
                    "preview": url})
    return out[:n]


def search_aic(q: str, n: int) -> list[dict]:
    r = requests.get(f"{AIC}/search", params={"q": q, "limit": n * 2, "query[term][is_public_domain]": "true",
                                               "fields": "id,title,image_id,is_public_domain,date_display,place_of_origin"},
                     headers=UA, timeout=60)
    r.raise_for_status()
    out = []
    for o in r.json().get("data") or []:
        if not o.get("image_id"):
            continue
        out.append({"source": "Art Institute of Chicago", "id": f"aic:{o['id']}",
                    "title": f"{o.get('title', '')} ({o.get('date_display', '')}, {o.get('place_of_origin', '')})",
                    "license": "domaine public" if o.get("is_public_domain") else "non libre",
                    "free": bool(o.get("is_public_domain")), "preview": f"{AIC_IIIF}/{o['image_id']}/full/400,/0/default.jpg"})
        if len(out) >= n:
            break
    return out


def search_films(q: str, n: int) -> list[dict]:
    """Films d'archives sur Commons, avec les contrôles de films.py (licence, IA, définition)."""
    from . import films
    r = requests.get(COMMONS_API, headers=UA, timeout=60, params={
        "action": "query", "format": "json", "list": "search", "srsearch": f"{q} filetype:video",
        "srnamespace": 6, "srlimit": n * 2})
    r.raise_for_status()
    titles = [x["title"] for x in r.json().get("query", {}).get("search", [])]
    try:                                       # Voice of America : ses propres vidéos sont dans le domaine public
        voa = requests.get(COMMONS_API, headers=UA, timeout=60, params={
            "action": "query", "format": "json", "list": "search", "srnamespace": 6, "srlimit": n,
            "srsearch": f'{q} "Voice of America" filetype:video'})
        voa.raise_for_status()
        titles += [x["title"] for x in voa.json().get("query", {}).get("search", []) if x["title"] not in titles]
    except requests.RequestException:
        pass
    meta = films.info(titles) if titles else {}
    out = []
    for t in titles:
        m = meta.get(t, {})
        why = films.check(t, m)
        out.append({"source": "Commons (film)", "id": t, "title": t[5:], "license": m.get("license", ""),
                    "free": not why, "preview": m.get("page"),
                    "detail": f"{films.best_height(m)} lignes, {float(m.get('duration') or 0):.0f} s"
                              + (f" ; refusé : {why[0].split(' : ', 1)[-1]}" if why else "")})
        if len(out) >= n:
            break
    return out


# mots qui disent « il parle » dans les langues des archives de la chaîne
SPEECH_WORDS = ("speech", "address", "discours", "allocution", "interview", "خطاب", "discurso", "Rede")


def _commons(params: dict) -> dict:
    r = requests.get(COMMONS_API, headers=UA, timeout=60, params={"action": "query", "format": "json", **params})
    r.raise_for_status()
    return r.json()


from .paroles import MEDIA_EXT  # noqa: E402


def commons_person_files(q: str, max_cats: int = 2, max_sub: int = 15) -> list[str]:
    """Sons et vidéos de la catégorie Commons de la personne (« Category:Haile Selassie ») et de ses
    sous-catégories (« Speeches by… », « Videos of… ») : bien plus qu'une recherche par mots."""
    cats = [x["title"] for x in _commons({"list": "search", "srsearch": q, "srnamespace": 14, "srlimit": max_cats})
            .get("query", {}).get("search", [])]
    seen, files = set(), []
    todo = list(cats)
    for c in cats:
        sub = _commons({"list": "categorymembers", "cmtitle": c, "cmtype": "subcat", "cmlimit": 100})
        subs = [x["title"] for x in sub.get("query", {}).get("categorymembers", [])]
        pri = [x for x in subs if re.search(r"(?i)speech|audio|video|sound|voice|film|discours|recording", x)]
        todo += pri[:max_sub]
    for c in todo:
        if c in seen:
            continue
        seen.add(c)
        res = _commons({"list": "categorymembers", "cmtitle": c, "cmtype": "file", "cmlimit": 200})
        for x in res.get("query", {}).get("categorymembers", []):
            if x["title"].lower().endswith(MEDIA_EXT):
                files.append(x["title"])
    return files


def search_loc_media(q: str, n: int) -> list[dict]:
    """Sons et films de la Library of Congress (discours, actualités du gouvernement américain), droits vérifiés."""
    out = []
    for fmt in ("audio", "video"):
        r = requests.get(f"{LOC}/search/", headers=UA, timeout=60,
                         params={"q": q, "fo": "json", "c": n, "fa": f"online-format:{fmt}"})
        r.raise_for_status()
        for it in r.json().get("results", []):
            ident = (it.get("id") or "").rstrip("/").split("/")[-1]
            if not ident:
                continue
            rights = " ".join(_strings(it.get("rights_advisory")) + _strings(it.get("rights")))
            out.append({"source": f"Library of Congress ({fmt})", "id": f"loc:{ident}",
                        "title": it.get("title", ""), "license": rights[:80] or "à vérifier (fetch la contrôle)",
                        "free": bool(LOC_FREE.search(rights)) if rights else None,
                        "preview": it.get("url") or f"{LOC}/item/{ident}/", "detail": (it.get("date") or "")[:20]})
    return out[:n]


def search_paroles(q: str, n: int) -> list[dict]:
    """Vraies voix d'archives : catégorie Commons de la personne, mots-clés en plusieurs langues (sons et films qui
    ont le son) et Library of Congress ; licences contrôlées par paroles.py. À écouter ensuite (paroles ecouter)."""
    from . import films, paroles
    titles = commons_person_files(q)
    for words in [q] + [f"{q} {w}" for w in SPEECH_WORDS[:4]] + [f'{q} "Voice of America"']:
        for ft in ("audio", "video"):
            try:
                res = _commons({"list": "search", "srsearch": f"{words} filetype:{ft}", "srnamespace": 6, "srlimit": n})
            except requests.RequestException:
                continue
            titles += [x["title"] for x in res.get("query", {}).get("search", [])]
    titles = list(dict.fromkeys(titles))[:60]
    meta = films.info(titles) if titles else {}
    out = []
    for t in titles:
        m = meta.get(t, {})
        why = paroles.check_commons(t, m)
        out.append({"source": f"Commons ({(m.get('mediatype') or '?').lower()})", "id": t, "title": t[5:],
                    "license": m.get("license", ""), "free": not why, "preview": m.get("page"),
                    "detail": f"{float(m.get('duration') or 0):.0f} s" + (f" ; refusé : {why[0].split(' : ', 1)[-1]}" if why else "")})
    out.sort(key=lambda r: not r["free"])
    try:
        out += search_loc_media(q, n)
    except requests.RequestException as e:
        print(f"   Library of Congress indisponible : {type(e).__name__}")
    from . import sources_plus
    for kind in ("audio", "video"):           # Archives nationales américaines : discours, visites officielles, VOA
        try:
            out += sources_plus.search_nara(q, n, kind)
        except (requests.RequestException, sources_plus.NotFree, KeyError, ValueError) as e:
            print(f"   NARA ({kind}) indisponible : {str(e)[:90] or type(e).__name__}")
    return out[: 4 * n]


def search(q: str, n: int = 8) -> list[dict]:
    res = []
    for fn in (search_commons, search_met, search_loc, search_cma, search_aic):
        try:
            res += fn(q, n)
        except requests.RequestException as e:
            print(f"   {fn.__name__} indisponible : {type(e).__name__}")
    from . import sources_plus
    res += sources_plus.search_images(q, n)       # Smithsonian, Flickr (Commons), Archives nationales américaines
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Chercher des archives libres (Commons, The Met, Library of Congress, Cleveland, Chicago)")
    ap.add_argument("query")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--films", action="store_true", help="films d'archives libres (Commons) au lieu des images")
    ap.add_argument("--paroles", action="store_true", help="vraies voix d'archives (discours, interviews) libres")
    a = ap.parse_args(argv)
    if a.paroles:
        try:
            res = search_paroles(a.query, a.n)
        except requests.RequestException as e:
            print(f"   recherche de paroles indisponible : {type(e).__name__}"); return 1
        for r in res:
            mark = {True: "✅", False: "⛔", None: "❔"}[r["free"]]
            print(f"{mark} [{r['source']}] {r['id']}\n     {r.get('detail', '')}\n     licence : {r['license']}  page : {r['preview']}")
        print("\nÉcoute chaque ✅ avant de choisir : uv run python -m auracontent.channels.frontieres.paroles ecouter "
              "\"File:…\" (ou loc:…) ; la transcription horodatée dit qui parle et donne start, end et text. Dans "
              "plan.json \"paroles\" : \"file\" (Commons) ou \"loc\" (Library of Congress).")
        return 0
    if a.films:
        try:
            res = search_films(a.query, a.n)
        except requests.RequestException as e:
            print(f"   recherche de films indisponible : {type(e).__name__}"); return 1
        from . import films_libres
        res += films_libres.search(a.query, a.n)         # Internet Archive, Library of Congress, Europeana
        for r in res:
            print(f"{'✅' if r['free'] else '⛔'} [{r.get('source', 'Commons')}] {r['id']}\n     {r['detail']}\n     "
                  f"licence : {r['license']}  page : {r['preview']}")
        print("\nÀ mettre dans plan.json \"films\" : l'identifiant (File:…, ia:…, loc:…, europeana:…) ✅ seulement ; "
              "regarde le passage choisi sur sa page (pas de logo incrusté, image nette).")
        return 0
    for r in search(a.query, a.n):
        mark = "✅" if r["free"] else "⛔"
        print(f"{mark} [{r['source']}] {r['id']}\n     {r['title'][:110]}\n     licence : {r['license']}  aperçu : {r['preview']}")
    print("\nÀ mettre dans plan.json \"images\" : l'identifiant (File:…, met:…, loc:…, cma:…, aic:…, si:…, flickr:…, "
          "nara:…). ⛔ = pas libre : interdit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
