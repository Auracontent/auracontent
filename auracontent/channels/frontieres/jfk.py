"""Bibliothèque présidentielle John F. Kennedy (29/12/2026, demande du créateur) : sons et films de la Maison-Blanche, dont
les visites de dirigeants africains (1961-1963). Partie des Archives nationales américaines, mais fichiers sur son propre site.

  "films":   {"visite": "jfk:USG-01-L"}
  "paroles": {"kennedy": {"jfk": "JFKWHA-082-001", "qui": "John F. Kennedy", …}}
L'identifiant est le « Digital Identifier » de la notice (ou le chemin complet après /asset-viewer/archives/). Seulement les
notices dont le champ « Copyright Status » dit « Public Domain » : la bibliothèque a aussi des documents protégés (télévisions,
agences). La notice ne dit pas toujours qui parle : écouter avant de choisir (paroles.py, `ecouter "jfk:…"`).
Pas de recherche automatique : les notices se trouvent sur https://www.jfklibrary.org/archives/search.
"""
from __future__ import annotations

import html
import re
from urllib.parse import urlparse

import requests

from .commons import UA

SITE = "https://www.jfklibrary.org"
IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_\-/]{3,120}")
HOTES = ("jfklibrary.org", "cloudflarestream.com")            # là où le site range ses sons et ses films
EXT = {"AUDIO": (".mp3", ".wav", ".m4a"), "VIDEO": (".mp4", ".m4v", ".webm")}


def _texte(page: str) -> str:
    page = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


def _champ(texte: str, nom: str, n: int = 60) -> str:
    m = re.search(re.escape(nom) + r"\s*:?\s*(.{0,%d})" % n, texte)
    return m.group(1).strip() if m else ""


def _medias(page: str) -> dict[str, str]:
    """Premier son et premier film téléchargeables de la notice."""
    out: dict[str, str] = {}
    for u in re.findall(r"""(?:href|src)=["']([^"']+)["']""", page):
        u = html.unescape(u); p = urlparse(u)
        if p.scheme != "https" or not any(p.hostname == h or str(p.hostname).endswith("." + h) for h in HOTES):
            continue
        for kind, ext in EXT.items():
            if p.path.lower().endswith(ext):
                out.setdefault(kind, u)
    return out


def info(ident: str) -> dict:
    """Métadonnées au format de films.info ; `license` ne dit « Public domain » que si la notice le dit."""
    ident = str(ident).strip().strip("/")
    if not IDENT.fullmatch(ident):
        raise ValueError(f"identifiant JFK « {ident[:40]} » illisible (ex. JFKWHA-082-001)")
    r = None
    for url in (f"{SITE}/asset-viewer/archives/{ident}", f"{SITE}/Asset-Viewer/Archives/{ident}.aspx"):
        r = requests.get(url, headers=UA, timeout=60)
        if r.status_code != 404:
            break
    r.raise_for_status()
    texte = _texte(r.text); med = _medias(r.text)
    statut = _champ(texte, "Copyright Status")
    libre = re.match(r"(?i)public domain\b", statut)
    titres = [_texte(x) for x in re.findall(r"(?is)<h1[^>]*>(.*?)</h1>", r.text)]
    titre = next((t for t in titres if t and t.lower() != "archives"), "")
    kind = "VIDEO" if "VIDEO" in med else "AUDIO" if "AUDIO" in med else ""
    return {"url": med.get(kind), "audio": med.get("AUDIO") or med.get("VIDEO"), "page": r.url, "mediatype": kind, "width": None,
            "height": None, "duration": None, "size": None, "derivatives": [],
            "license": "Public domain (John F. Kennedy Presidential Library)" if libre
                       else "inconnue (la notice ne la déclare pas libre)",      # sans citer la page : films.check y lirait « public domain »
            "author": "John F. Kennedy Presidential Library", "title": titre, "text": f"{ident} {titre} {texte[:3000]}"}
