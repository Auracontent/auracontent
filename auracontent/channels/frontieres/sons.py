"""Vrais sons enregistrés (Freesound) : instruments et bruitages d'« Avant les Frontières ».

Les sons calculés (palettes.py) ne sonnent pas comme de vrais instruments : une peau de djembé frappée à la main ne
se calcule pas. Le moteur joue donc, quand ils existent, de VRAIS enregistrements libres :
  - instruments : frappes (djembé basse / ton / claqué, doundoun, shekere, cloche, tambour parlant, darbuka, bendir,
    hochets) et notes (kora, balafon, mbira, oud, marimba, ngoni, krar, valiha), accordées à la note voulue ;
  - bruitages : feu, foule, chevaux, canon, fusils, vent, pluie, mer, marché, nuit, pas, bateau (plan.json
    "bruitages", voir docs/frontieres.md section 9).

Licences : SEULEMENT « Creative Commons 0 » (libre de tout) et « Attribution » (CC BY : l'auteur est cité dans la
description, crédits ajoutés tout seuls). « Attribution NonCommercial » et toute autre licence sont refusées : la
chaîne est monétisée.

Bibliothèque : assets/frontieres/sons/<emplacement>/<id>.ogg + catalogue.json (titre, auteur, licence, page, note).
Elle est remplie par le workflow (secret FREESOUND_API_KEY) et versionnée : une fois là, plus besoin de l'API.
Choix à la main : assets/frontieres/sons/choix.json {"djembe_basse": [54020, ...]} l'emporte sur la recherche.

    uv run python -m auracontent.channels.frontieres.sons fetch            # emplacements manquants
    uv run python -m auracontent.channels.frontieres.sons fetch --refaire kora
    uv run python -m auracontent.channels.frontieres.sons liste
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
import requests

from config.settings import ASSETS_DIR

API = "https://freesound.org/apiv2"
LIB = ASSETS_DIR / "frontieres" / "sons"
SR = 44100
VARIANTES = 3          # sons gardés par emplacement : on les alterne (une frappe n'est jamais deux fois identique)
FIELDS = "id,name,username,license,previews,duration,url,tags,avg_rating,num_downloads"

# emplacement -> (recherches à essayer dans l'ordre, durée min-max en s, genre)
#   genre : "frappe" (percussion), "note" (instrument accordé : la hauteur est mesurée), "bruitage"
SLOTS = {
    "djembe_basse": (["djembe bass", "djembe low"], (0.12, 2.5), "frappe"),
    "djembe_ton": (["djembe tone", "djembe open"], (0.08, 2.0), "frappe"),
    "djembe_claque": (["djembe slap"], (0.05, 1.5), "frappe"),
    "doundoun": (["dundun", "dunun", "doundoun"], (0.12, 2.5), "frappe"),
    "shekere": (["shekere", "shekere shake"], (0.05, 1.5), "frappe"),
    "hochet": (["shaker african", "caxixi", "seed shaker"], (0.05, 1.2), "frappe"),
    "cloche": (["agogo bell", "cowbell african", "gankogui"], (0.08, 2.0), "frappe"),
    "tambour_parlant": (["talking drum"], (0.15, 2.5), "frappe"),
    "darbuka_doum": (["darbuka doum", "darbuka dum", "doumbek doum"], (0.1, 2.0), "frappe"),
    "darbuka_tek": (["darbuka tek", "darbuka tak", "doumbek tek"], (0.05, 1.5), "frappe"),
    "bendir": (["bendir", "frame drum hit"], (0.12, 2.5), "frappe"),
    "kora": (["kora note", "kora pluck", "kora"], (0.4, 4.0), "note"),
    "balafon": (["balafon note", "balafon", "african xylophone"], (0.2, 3.0), "note"),
    "mbira": (["mbira note", "kalimba note", "kalimba single"], (0.3, 4.0), "note"),
    "oud": (["oud note", "oud pluck", "oud single"], (0.3, 4.0), "note"),
    "marimba": (["marimba note", "marimba single"], (0.3, 3.0), "note"),
    "ngoni": (["ngoni", "n'goni", "lute pluck african"], (0.3, 3.0), "note"),
    "krar": (["krar", "lyre pluck", "lyre note"], (0.3, 4.0), "note"),
    "valiha": (["valiha", "zither pluck", "tube zither"], (0.3, 4.0), "note"),
    "feu": (["fire crackling", "bonfire crackle"], (8, 90), "bruitage"),
    "foule": (["crowd murmur outdoor", "crowd ambience"], (8, 90), "bruitage"),
    "chevaux": (["horses galloping", "horse gallop"], (3, 60), "bruitage"),
    "canon": (["cannon shot", "cannon fire"], (1, 15), "bruitage"),
    "fusils": (["distant gunfire", "musket shots", "rifle shots distant"], (2, 40), "bruitage"),
    "vent": (["wind desert", "wind ambience"], (8, 90), "bruitage"),
    "pluie": (["tropical rain", "heavy rain"], (8, 90), "bruitage"),
    "mer": (["ocean waves beach", "sea waves"], (8, 90), "bruitage"),
    "marche": (["african market ambience", "market crowd africa"], (8, 120), "bruitage"),
    "nuit": (["african night insects", "night crickets savanna"], (8, 120), "bruitage"),
    "pas": (["marching soldiers footsteps", "troops marching"], (3, 60), "bruitage"),
    "bateau": (["wooden ship creaking", "sailing ship"], (5, 90), "bruitage"),
}
BRUITAGES = [k for k, v in SLOTS.items() if v[2] == "bruitage"]


# ---------- licences ----------
def licence(raw: str) -> str | None:
    """« CC0 », « CC BY 4.0 » / « CC BY 3.0 »…, ou None si la licence n'est pas utilisable (NC, Sampling+, inconnue).
    Freesound donne soit le nom (« Creative Commons 0 », « Attribution »), soit l'adresse de la licence."""
    r = (raw or "").strip().lower()
    if not r or "noncommercial" in r or "by-nc" in r or "sampling" in r or "nd" in re.split(r"[/\s-]", r):
        return None
    if r == "creative commons 0" or "publicdomain/zero" in r or r == "cc0":
        return "CC0"
    m = re.search(r"licenses/by/(\d\.\d)", r)
    if m:
        return f"CC BY {m.group(1)}"
    if r == "attribution":
        return "CC BY"
    return None


# ---------- API ----------
def _key() -> str:
    k = os.getenv("FREESOUND_API_KEY", "").strip()
    if not k:
        raise RuntimeError("FREESOUND_API_KEY absent : ajoute la clé API Freesound en secret GitHub")
    return k


def _get(url: str, **params) -> dict:
    for wait in (5, 20, 60, None):
        r = requests.get(url, params=params, headers={"Authorization": f"Token {_key()}"}, timeout=60)
        if r.status_code == 429 and wait:
            time.sleep(wait); continue
        r.raise_for_status()
        return r.json()
    return {}


def search(slot: str, n: int = 25) -> list[dict]:
    """Candidats libres pour un emplacement, les mieux notés d'abord (CC0 puis CC BY)."""
    queries, (dmin, dmax), _ = SLOTS[slot]
    found: dict[int, dict] = {}
    for q in queries:
        for lic in ('"Creative Commons 0"', '"Attribution"'):
            res = _get(f"{API}/search/", query=q, fields=FIELDS, page_size=n, sort="rating_desc",
                       filter=f"license:{lic} duration:[{dmin} TO {dmax}]")
            for s in res.get("results", []):
                if licence(s.get("license", "")) and s["id"] not in found:
                    found[s["id"]] = s
        if len(found) >= VARIANTES * 3:
            break
    ranked = sorted(found.values(), key=lambda s: (licence(s["license"]) != "CC0",
                                                   -(s.get("avg_rating") or 0) * np.log1p(s.get("num_downloads") or 0)))
    return ranked


def sound(sound_id: int) -> dict:
    return _get(f"{API}/sounds/{sound_id}/", fields=FIELDS)


# ---------- analyse ----------
def decode(path: Path) -> np.ndarray:
    """Fichier audio -> mono float 44,1 kHz (ffmpeg)."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).astype(np.float64)


def trim_onset(x: np.ndarray, floor: float = 0.02) -> np.ndarray:
    """Coupe le silence avant l'attaque (une frappe doit tomber pile sur le temps)."""
    if not len(x):
        return x
    i = int(np.argmax(np.abs(x) > floor * (np.abs(x).max() + 1e-12)))
    return x[max(0, i - int(0.002 * SR)):]


def pitch(x: np.ndarray) -> tuple[float, float]:
    """(fréquence fondamentale en Hz, confiance 0-1) d'une note, par autocorrélation sur le corps du son
    (après l'attaque, qui est bruitée)."""
    a = int(0.04 * SR); seg = x[a:a + int(0.25 * SR)]
    if len(seg) < 2048 or np.abs(seg).max() < 1e-4:
        return 0.0, 0.0
    seg = (seg - seg.mean()) * np.hanning(len(seg))
    f = np.fft.rfft(seg, 2 * len(seg)); ac = np.fft.irfft(f * np.conj(f))[: len(seg)]
    ac /= ac[0] + 1e-12
    lo, hi = int(SR / 1200), int(SR / 50)                  # notes de 50 à 1200 Hz
    k = lo + int(np.argmax(ac[lo:hi]))
    if 0 < k < len(ac) - 1:                                # interpolation parabolique
        y0, y1, y2 = ac[k - 1], ac[k], ac[k + 1]
        k = k + 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2 + 1e-12)
    return SR / k, float(max(0.0, ac[int(round(k))]))


# ---------- bibliothèque ----------
def catalogue() -> dict:
    f = LIB / "catalogue.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def _save_catalogue(cat: dict) -> None:
    LIB.mkdir(parents=True, exist_ok=True)
    (LIB / "catalogue.json").write_text(json.dumps(cat, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def _download(s: dict, path: Path) -> bool:
    url = (s.get("previews") or {}).get("preview-hq-ogg") or (s.get("previews") or {}).get("preview-hq-mp3")
    if not url:
        return False
    r = requests.get(url, timeout=120)
    if r.status_code != 200 or len(r.content) < 1000:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return True


def fetch_slot(slot: str, pinned: list[int] | None = None) -> list[dict]:
    """Remplit un emplacement : VARIANTES sons libres, vérifiés (licence ; note nette pour un instrument)."""
    kind = SLOTS[slot][2]
    cands = [sound(i) for i in pinned] if pinned else search(slot)
    kept = []
    for s in cands:
        lic = licence(s.get("license", ""))
        if not lic:
            print(f"   {slot} : {s.get('id')} refusé (licence « {s.get('license')} »)"); continue
        path = LIB / slot / f"{s['id']}.ogg"
        if not path.exists() and not _download(s, path):
            continue
        entry = {"id": s["id"], "titre": s.get("name", ""), "auteur": s.get("username", ""), "licence": lic,
                 "page": s.get("url") or f"https://freesound.org/s/{s['id']}/", "fichier": f"{slot}/{s['id']}.ogg"}
        if kind == "note":
            f0, conf = pitch(trim_onset(decode(path)))
            if conf < 0.5 and not pinned:                 # pas une note nette (accord, bruit, boucle) : suivant
                path.unlink(missing_ok=True); continue
            entry["hz"] = round(f0, 2)
        kept.append(entry)
        if len(kept) >= VARIANTES:
            break
        time.sleep(0.3)
    return kept


def fetch(slots: list[str] | None = None, redo: list[str] | None = None) -> dict:
    cat = catalogue()
    choix_f = LIB / "choix.json"
    choix = json.loads(choix_f.read_text(encoding="utf-8")) if choix_f.exists() else {}
    for slot in slots or list(SLOTS):
        if cat.get(slot) and slot not in (redo or []):
            continue
        try:
            got = fetch_slot(slot, choix.get(slot))
        except requests.RequestException as e:
            print(f"   {slot} : Freesound indisponible ({type(e).__name__})"); continue
        if got:
            cat[slot] = got
            print(f"   {slot} : {len(got)} son(s) — " + ", ".join(f"{e['auteur']} ({e['licence']})" for e in got))
        else:
            print(f"   ⚠️ {slot} : aucun son libre et net trouvé (le moteur garde le son calculé)")
        _save_catalogue(cat)
    return cat


# ---------- lecture au rendu ----------
@lru_cache(maxsize=256)
def _load(fichier: str) -> np.ndarray:
    x = trim_onset(decode(LIB / fichier))
    return x / (np.abs(x).max() + 1e-12)


class Library:
    """Ce que le moteur joue : vrais sons si l'emplacement est rempli, sinon None (le moteur garde la synthèse)."""

    def __init__(self, cat: dict | None = None):
        self.cat = catalogue() if cat is None else cat
        self.turn: dict[str, int] = {}
        self.used: dict[str, dict] = {}

    def has(self, slot: str) -> bool:
        return bool(self.cat.get(slot))

    def _pick(self, slot: str) -> dict:
        k = self.turn.get(slot, 0); self.turn[slot] = k + 1
        e = self.cat[slot][k % len(self.cat[slot])]
        self.used[f"{slot}/{e['id']}"] = e
        return e

    def hit(self, slot: str, amp: float, max_s: float = 2.5) -> np.ndarray | None:
        if not self.has(slot):
            return None
        x = _load(self._pick(slot)["fichier"])[: int(max_s * SR)]
        fade = min(len(x), int(0.03 * SR))
        x = x.copy(); x[len(x) - fade:] *= np.linspace(1, 0, fade)
        return amp * x

    def note(self, slot: str, f: float, amp: float, max_s: float = 3.0) -> np.ndarray | None:
        """Note jouée à la fréquence `f` : le vrai son, rééchantillonné depuis sa hauteur mesurée (au plus une
        octave d'écart ; au-delà, le timbre se déforme : None, le moteur garde la synthèse)."""
        if not self.has(slot):
            return None
        e = self._pick(slot)
        if not e.get("hz"):
            return None
        ratio = f / e["hz"]
        while ratio > 1.5:                                 # même note une octave plus bas : timbre plus naturel
            ratio /= 2
        while ratio < 0.67:
            ratio *= 2
        x = _load(e["fichier"])
        n = int(min(len(x) / ratio, max_s * SR))
        y = np.interp(np.arange(n) * ratio, np.arange(len(x)), x)
        fade = min(n, int(0.05 * SR)); y[n - fade:] *= np.linspace(1, 0, fade)
        return amp * y

    def ambience(self, slot: str, dur: float, amp: float) -> np.ndarray | None:
        """Bruitage de `dur` secondes (bouclé en fondu s'il est plus court), fondu d'entrée et de sortie."""
        if not self.has(slot):
            return None
        x = _load(self._pick(slot)["fichier"])
        n = int(dur * SR)
        if len(x) < n:
            reps = int(np.ceil(n / max(1, len(x) - SR))) + 1
            xf = int(min(SR, len(x) // 4)); out = np.zeros(reps * len(x)); pos = 0
            for _ in range(reps):
                seg = x.copy()
                if xf:
                    seg[:xf] *= np.linspace(0, 1, xf); seg[-xf:] *= np.linspace(1, 0, xf)
                out[pos:pos + len(seg)] += seg; pos += len(seg) - xf
            x = out
        y = x[:n].copy()
        f = min(len(y) // 3, int(1.5 * SR))
        if f:
            y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
        return amp * y

    def credits(self) -> list[str]:
        """« auteur (licence) » des sons CC BY utilisés (les CC0 n'en demandent pas)."""
        out = []
        for e in self.used.values():
            if e["licence"].startswith("CC BY"):
                s = f"{e['auteur']} ({e['licence']})"
                if s not in out:
                    out.append(s)
        return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Bibliothèque de vrais sons libres (Freesound)")
    ap.add_argument("action", choices=["fetch", "liste"])
    ap.add_argument("slots", nargs="*")
    ap.add_argument("--refaire", nargs="*", default=[])
    a = ap.parse_args(argv)
    if a.action == "liste":
        cat = catalogue()
        for slot in SLOTS:
            print(f"{'✅' if cat.get(slot) else '·'} {slot:16s} " + ", ".join(f"{e['id']} {e['auteur']} ({e['licence']})"
                                                                          for e in cat.get(slot, [])))
        return 0
    if not os.getenv("FREESOUND_API_KEY"):
        print("FREESOUND_API_KEY absent : bibliothèque inchangée (le moteur garde les sons calculés)")
        return 0
    fetch(a.slots or None, a.refaire)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
