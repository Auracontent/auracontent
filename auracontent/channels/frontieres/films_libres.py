"""Films d'archives libres hors Commons (23/12/2026) : Internet Archive (collections libres seulement), Library of
Congress, Europeana (réutilisation libre). Mêmes règles que films.py : licence vérifiée à chaque téléchargement,
jamais d'IA, définition minimale ; seulement la matière brute (actualités, films d'information), qu'on monte avec
notre récit (YouTube refuse la monétisation d'un film remis en ligne tel quel : « contenu réutilisé »).

plan.json, "films" :
  "accra57":  "ia:1957-03-07_A_New_Nation"            Internet Archive : identifiant de la notice
  "geneve36": "loc:<identifiant>"                      Library of Congress : « no known restrictions »
  "congo60":  "europeana:/2051906/data_euscreenXL_…"   Europeana : rights = domaine public, CC0, CC BY, CC BY-SA
                                                        (clé gratuite : EUROPEANA_API_KEY)
  "visite62": "jfk:USG-01-L"                           Bibliothèque Kennedy, « Public Domain » seulement (jfk.py)
Chaque fonction rend les mêmes métadonnées que films.info (url, page, mediatype, height, duration, license,
author, text, derivatives) : films.check et films.sources_for s'appliquent sans changement.
"""
from __future__ import annotations

import os
import re
from urllib.parse import quote

import requests

from .commons import UA

PREFIXES = ("ia:", "loc:", "europeana:", "nara:", "jfk:")
# Internet Archive : seules ces collections sont sûres (domaine public vérifié par l'archive ou par la loi
# américaine) ; ailleurs, seulement une licence Creative Commons libre écrite dans la notice.
IA_FREE_COLLECTIONS = {"prelinger", "universal_newsreels", "fedflix", "nasa", "usgovernmentdocuments",
                       "newsandpublicaffairs_universalnewsreels"}
FREE_URL = re.compile(r"creativecommons\.org/(publicdomain/(zero|mark)|licenses/(by|by-sa)/)", re.I)
NOT_FREE_URL = re.compile(r"(-nc|-nd|/nc|/nd)", re.I)
IA_VIDEO_FORMATS = ("h.264", "mpeg4", "512kb mpeg4", "ogg video", "matroska", "webm")


def is_external(ref: str) -> bool:
    return str(ref).startswith(PREFIXES)


def _s(x) -> str:
    if isinstance(x, list):
        return " ".join(_s(v) for v in x)
    return str(x or "")


def _length(x) -> float | None:
    """Durée d'un fichier Internet Archive : « 123.4 » ou « 02:03 »."""
    from .films import parse_start
    try:
        return parse_start(x) or None if x else None
    except ValueError:
        return None


def ia_info(ident: str) -> dict:
    r = requests.get(f"https://archive.org/metadata/{ident}", headers=UA, timeout=60)
    r.raise_for_status()
    d = r.json(); md = d.get("metadata") or {}
    if not md:
        return {}
    cols = {c.lower() for c in (md.get("collection") if isinstance(md.get("collection"), list) else [md.get("collection")]) if c}
    lic_url = _s(md.get("licenseurl"))
    if lic_url and FREE_URL.search(lic_url) and not NOT_FREE_URL.search(lic_url):
        lic = "CC0" if "zero" in lic_url else "Public domain" if "mark" in lic_url else \
              "CC BY-SA" if "by-sa" in lic_url else "CC BY"
    elif cols & IA_FREE_COLLECTIONS:
        lic = f"Public domain (Internet Archive, collection {sorted(cols & IA_FREE_COLLECTIONS)[0]})"
    else:
        lic = f"inconnue (collections : {', '.join(sorted(cols)) or 'aucune'})"
    vids = [f for f in d.get("files", []) if any(v in _s(f.get("format")).lower() for v in IA_VIDEO_FORMATS)]
    def h(f): return int(float(f.get("height") or 0))
    vids.sort(key=lambda f: (h(f) > 1080, -h(f)))
    ders = [{"src": f"https://archive.org/download/{ident}/{quote(f['name'])}", "height": h(f)} for f in vids if h(f)]
    best = vids[0] if vids else {}
    return {"url": f"https://archive.org/download/{ident}/{quote(best['name'])}" if best else None,
            "page": f"https://archive.org/details/{ident}", "mediatype": "VIDEO" if vids else _s(md.get("mediatype")).upper(),
            "width": int(float(best.get("width") or 0)) or None, "height": h(best) or None,
            "duration": _length(best.get("length")),
            "size": int(best.get("size") or 0) or None, "derivatives": ders, "license": lic,
            "author": _s(md.get("creator"))[:120] or "Internet Archive",
            "text": " ".join([ident, _s(md.get("title")), _s(md.get("description")), _s(md.get("subject"))])}


def loc_info(ident: str) -> dict:
    from .sources import LOC_FREE, _strings
    ident = ident.strip("/").split("/")[-1]
    r = requests.get(f"https://www.loc.gov/item/{ident}/", params={"fo": "json"}, headers=UA, timeout=60)
    r.raise_for_status()
    d = r.json(); item = d.get("item", {})
    rights = " ".join(_strings(item.get("rights_advisory")) + _strings(item.get("rights")) + _strings(d.get("rights")))
    files = []
    for res in d.get("resources", []) or []:
        for group in res.get("files", []) or []:
            for f in (group if isinstance(group, list) else [group]):
                if isinstance(f, dict) and str(f.get("mimetype", "")).startswith("video/") and f.get("url"):
                    files.append(f)
    files.sort(key=lambda f: (int(f.get("height") or 0) > 1080, -int(f.get("height") or 0), -int(f.get("size") or 0)))
    best = files[0] if files else {}
    return {"url": best.get("url"), "page": f"https://www.loc.gov/item/{ident}/",
            "mediatype": "VIDEO" if files else "", "height": int(best.get("height") or 0) or None,
            "width": int(best.get("width") or 0) or None, "duration": None, "size": int(best.get("size") or 0) or None,
            "derivatives": [{"src": f["url"], "height": int(f.get("height") or 0)} for f in files if f.get("height")],
            "license": ("Public domain (Library of Congress : " + rights[:60] + ")") if LOC_FREE.search(rights)
                       else f"inconnue (« {rights[:80] or 'aucune mention'} »)",
            "author": ", ".join(_strings(item.get("contributor_names"))[:2]) or "Library of Congress",
            "text": " ".join([ident, item.get("title", ""), *_strings(item.get("notes")), *_strings(item.get("subject"))])}


def europeana_info(rid: str) -> dict:
    key = os.getenv("EUROPEANA_API_KEY")
    if not key:
        raise requests.RequestException("EUROPEANA_API_KEY absente (clé gratuite sur pro.europeana.eu)")
    rid = "/" + rid.strip("/")
    r = requests.get(f"https://api.europeana.eu/record/v2{rid}.json", params={"wskey": key}, headers=UA, timeout=60)
    r.raise_for_status()
    obj = r.json().get("object") or {}
    agg = (obj.get("aggregations") or [{}])[0]
    rights = _s((agg.get("edmRights") or {}).get("def"))
    url = agg.get("edmIsShownBy")
    prox = (obj.get("proxies") or [{}])[0]
    title = _s(next(iter((prox.get("dcTitle") or {}).values()), ""))
    free = FREE_URL.search(rights) and not NOT_FREE_URL.search(rights)
    return {"url": url, "page": agg.get("edmIsShownAt") or f"https://www.europeana.eu/item{rid}",
            "mediatype": "VIDEO" if _s(obj.get("type")).upper() == "VIDEO" and url else _s(obj.get("type")).upper(),
            "height": None, "width": None, "duration": None, "size": None, "derivatives": [],
            "license": ("CC0" if "zero" in rights else "Public domain" if "mark" in rights else
                        "CC BY-SA" if "by-sa" in rights else "CC BY") if free else f"inconnue ({rights or 'aucune'})",
            "author": _s(agg.get("edmDataProvider") and next(iter(agg["edmDataProvider"].values()), "")) or "Europeana",
            "text": " ".join([rid, title, _s(next(iter((prox.get("dcDescription") or {}).values()), ""))])}


def info(ref: str) -> dict:
    """Métadonnées d'un film hors Commons, au format de films.info ; {} si introuvable."""
    kind, _, ident = ref.partition(":")
    if kind == "nara":                         # Archives nationales américaines (sources_plus.py)
        from . import sources_plus
        try:
            return sources_plus.nara_info(ident, "video")
        except sources_plus.NotFree:
            return {}
    if kind == "jfk":                          # Bibliothèque Kennedy (jfk.py)
        from . import jfk
        return jfk.info(ident)
    return {"ia": ia_info, "loc": loc_info, "europeana": europeana_info}[kind](ident)


# ---------- recherche ----------
def search_ia(q: str, n: int) -> list[dict]:
    cols = " OR ".join(sorted(IA_FREE_COLLECTIONS))
    r = requests.get("https://archive.org/advancedsearch.php", headers=UA, timeout=60, params={
        "q": f"({q}) AND mediatype:movies AND (collection:({cols}) OR licenseurl:*creativecommons*)",
        "fl[]": ["identifier", "title", "year"], "rows": n, "output": "json"})
    r.raise_for_status()
    return [{"id": f"ia:{d['identifier']}", "title": _s(d.get("title")), "detail": _s(d.get("year"))}
            for d in r.json().get("response", {}).get("docs", [])]


def search_loc(q: str, n: int) -> list[dict]:
    r = requests.get("https://www.loc.gov/search/", headers=UA, timeout=60,
                     params={"q": q, "fo": "json", "c": n, "fa": "online-format:video"})
    r.raise_for_status()
    out = []
    for it in r.json().get("results", []):
        ident = (it.get("id") or "").rstrip("/").split("/")[-1]
        if ident:
            out.append({"id": f"loc:{ident}", "title": _s(it.get("title")), "detail": _s(it.get("date"))[:20]})
    return out


def search_europeana(q: str, n: int) -> list[dict]:
    key = os.getenv("EUROPEANA_API_KEY")
    if not key:
        return []
    r = requests.get("https://api.europeana.eu/record/v2/search.json", headers=UA, timeout=60, params={
        "wskey": key, "query": q, "qf": "TYPE:VIDEO", "reusability": "open", "media": "true", "rows": n})
    r.raise_for_status()
    return [{"id": f"europeana:{it['id']}", "title": _s(it.get("title")), "detail": _s(it.get("year"))}
            for it in r.json().get("items", []) if it.get("id")]


def search(q: str, n: int) -> list[dict]:
    """Films libres hors Commons, chacun vérifié (licence, IA, définition) comme au téléchargement."""
    from . import films
    found = []
    from . import sources_plus

    def nara(q, n):
        return [{"id": x["id"], "title": x["title"], "detail": x.get("detail", "")} for x in sources_plus.search_nara(q, n, "video")]
    for fn, name in ((search_ia, "Internet Archive"), (search_loc, "Library of Congress"), (search_europeana, "Europeana"),
                     (nara, "Archives nationales américaines")):
        try:
            found += [dict(x, source=name) for x in fn(q, n)]
        except (requests.RequestException, sources_plus.NotFree) as e:
            print(f"   {name} indisponible : {str(e)[:90] or type(e).__name__}")
    out = []
    for x in found:
        try:
            m = info(x["id"])
        except (requests.RequestException, ValueError, KeyError):
            m = {}
        why = films.check(x["id"], m)
        out.append({"source": x["source"], "id": x["id"], "title": x["title"], "license": m.get("license", ""),
                    "free": not why, "preview": m.get("page"),
                    "detail": f"{films.best_height(m) or '?'} lignes, {x.get('detail', '')}"
                              + (f" ; refusé : {why[0].split(' : ', 1)[-1]}" if why else "")})
    return out
