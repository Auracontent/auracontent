"""Paroles d'archives : la vraie voix d'une personnalité, entendue dans la vidéo sur le sujet qu'elle traite.

Un discours, une déclaration, une interview d'époque : quelques secondes de la personne elle-même, entre deux phrases
du narrateur. À l'écran : son nom et son titre en bas, une onde sonore rouge qui suit sa voix, et ses mots sous-titrés
(traduits en français s'il parle une autre langue).

plan.json :
  "paroles": {
    "<clé>": {"file": "File:Discours.ogg",          Wikimedia Commons (audio ou vidéo avec le son), licence libre
              "qui": "Haïlé Sélassié", "titre": "Empereur d'Éthiopie",
              "quand": "30 juin 1936", "ou": "Société des Nations, Genève"},
    "<clé2>": {"fichier": "paroles/src/onu_1984.wav",  fichier déposé dans l'épisode, pour un enregistrement sous
               "licence": "licence n° … du …",          licence : titulaire, licence et preuve (fichier dans l'épisode)
               "titulaire": "Nations unies", "preuve": "paroles/src/licence.pdf",
               "qui": "…", "titre": "…", "quand": "…", "ou": "…"}
  }
  "lines": [ ..., {"parole": "<clé>", "start": 83.5 | "1:23.5", "end": 91.0,
                   "text": "transcription mot pour mot, dans la langue d'origine",
                   "traduction": "en français, si la langue d'origine n'est pas le français",
                   "pause": 0.4}, ... ]

Une phrase `parole` n'est pas lue par Gemini : c'est l'extrait qui la remplace, à sa place dans la narration
(voice.py). Sortie : paroles/<clé>_<début>_<fin>.wav (24 kHz mono) et les crédits dans img/credits.json
(« parole:<clé> »), versionnés avec l'épisode.

Ce qui est refusé (règles d'or de la chaîne) :
  - un enregistrement qui n'est pas libre (Commons : domaine public, CC0, CC BY, CC BY-SA ; jamais NC, ND, « fair
    use ») et sans licence écrite du titulaire : la plupart des discours filmés après 1950 appartiennent à une
    télévision, à l'INA ou à l'ONU ; la voix ne se « cite » pas sans autorisation, et Content ID la reconnaît ;
  - une voix recréée, clonée ou « restaurée » par IA (titre, description et catégories contrôlés) : on n'invente
    jamais la voix d'une personne réelle. Sans enregistrement libre, ses mots passent en carton `citation`.

Chercher :  uv run python -m auracontent.channels.frontieres.sources "Haile Selassie speech" --paroles
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import requests

from .commons import API, FREE, PAUSE, UA
from .films import AI, info, parse_start

SR = 24000
MIN_SECONDS = 2.0
MAX_SECONDS = {"short": 15.0, "long": 45.0}   # un extrait : la personne dit UNE idée, le narrateur reprend
MAX_SHARE = {"short": 0.35, "long": 0.25}     # part de la voix totale : la vidéo reste racontée
NOT_FREE = re.compile(r"(?i)fair use|non[- ]free|\bnc\b|non[- ]commercial|\bnd\b|no deriv")
VOICE_AI = re.compile(AI.pattern + r"|voice clon\w*|voix clon\w*|cloned voice|synthetic voice|voix de synthèse|"
                      r"text[- ]to[- ]speech|\btts\b|elevenlabs|voice ?changer", re.I)


class NotUsable(RuntimeError):
    """Extrait refusé : licence, IA ou fichier."""


def lines_of(plan: dict) -> list[dict]:
    return [ln for ln in plan.get("lines", []) if ln.get("parole")]


def bounds(ln: dict) -> tuple[float, float]:
    return parse_start(ln.get("start", 0)), parse_start(ln.get("end", 0))


def segment_path(episode: Path, ln: dict) -> Path:
    a, b = bounds(ln)
    return episode / "paroles" / f"{ln['parole']}_{int(round(a * 10))}_{int(round(b * 10))}.wav"


def licensed(entry: dict) -> bool:
    """Enregistrement sous licence, déposé dans l'épisode (pas sur Commons)."""
    return bool(entry.get("fichier"))


def check_commons(title: str, m: dict) -> list[str]:
    if not m:
        return [f"{title} : introuvable sur Commons"]
    why = []
    if m.get("mediatype") and m["mediatype"] not in ("AUDIO", "VIDEO"):
        why.append(f"{title} : ni un son ni une vidéo ({m['mediatype']})")
    lic = m.get("license", "")
    if not FREE.search(lic) or NOT_FREE.search(lic):
        why.append(f"{title} : licence « {lic or 'inconnue'} » non libre pour une chaîne monétisée")
    hit = VOICE_AI.search(m.get("text", ""))
    if hit:
        why.append(f"{title} : voix recréée ou retouchée par IA (« {hit.group(0)} ») : interdit, seulement la vraie voix")
    return why


def check_licensed(episode: Path, key: str, e: dict) -> list[str]:
    why = [f"parole {key} : champ « {k} » manquant (enregistrement sous licence)"
           for k in ("licence", "titulaire", "preuve") if not str(e.get(k, "")).strip()]
    for k in ("fichier", "preuve"):
        if e.get(k) and not (episode / e[k]).exists():
            why.append(f"parole {key} : {e[k]} absent de l'épisode")
    return why


def _cut(src: str, a: float, b: float, path: Path) -> bool:
    """Extrait [a, b] du son, mono 24 kHz ; `src` peut être une adresse (ffmpeg ne lit que le passage utile)."""
    tmp = path.with_suffix(".part.wav")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-user_agent", UA["User-Agent"], "-ss", f"{max(0.0, a):.3f}",
           "-i", src, "-t", f"{b - a:.3f}", "-vn", "-sn", "-ac", "1", "-ar", str(SR), str(tmp)]
    if not src.startswith("http"):
        cmd.remove("-user_agent"); cmd.remove(UA["User-Agent"])
    try:
        ok = subprocess.run(cmd, timeout=600).returncode == 0
    except subprocess.TimeoutExpired:
        ok = False
    if ok and tmp.exists() and tmp.stat().st_size > SR * 2 * MIN_SECONDS:
        tmp.replace(path)
        return True
    tmp.unlink(missing_ok=True)
    return False


def fetch(episode: Path, plan: dict, credits: dict) -> list[str]:
    """Télécharge les extraits des phrases `parole`. Met les crédits dans `credits` ; renvoie les problèmes."""
    entries = plan.get("paroles") or {}
    lns = lines_of(plan)
    if not lns and not entries:
        return []
    problems = [f"phrase parole « {ln['parole']} » : absente de \"paroles\" dans plan.json"
                for ln in lns if ln["parole"] not in entries]
    out = episode / "paroles"; out.mkdir(exist_ok=True)
    titles = {k: (e["file"] if e["file"].startswith("File:") else "File:" + e["file"])
              for k, e in entries.items() if not licensed(e) and e.get("file")}
    meta = {}
    if titles:
        try:
            meta = info(list(titles.values()))
        except requests.RequestException as ex:
            return problems + [f"API Commons indisponible ({type(ex).__name__}) : licences des paroles non vérifiables"]
    for key, e in entries.items():
        if licensed(e):
            why = check_licensed(episode, key, e)
            src = str(episode / e["fichier"])
            cred = {"title": e["fichier"], "author": e.get("titulaire"), "license": e.get("licence"), "page": None}
        elif key in titles:
            m = meta.get(titles[key], {})
            why = [f"parole {key} : {w}" for w in check_commons(titles[key], m)]
            src = m.get("url")
            cred = {"title": titles[key], **{k: m.get(k) for k in ("author", "license", "page")}}
        else:
            problems.append(f"parole {key} : ni « file » (Commons) ni « fichier » (sous licence)")
            continue
        if why:
            problems += why
            continue
        for ln in [x for x in lns if x["parole"] == key]:
            a, b = bounds(ln)
            seg = segment_path(episode, ln)
            if seg.exists():
                continue
            if not (src and _cut(src, a, b, seg)):
                problems.append(f"parole {key} : extrait {a:.1f}-{b:.1f} s impossible à lire")
            time.sleep(PAUSE)
        credits[f"parole:{key}"] = {**cred, "qui": e.get("qui"), "quand": e.get("quand"), "ou": e.get("ou")}
    n = len(list(out.glob("*.wav")))
    if n:
        print(f"   paroles d'archives : {n} extrait(s)")
    return problems


# ---------- dans la voix ----------
def load(episode: Path, ln: dict, read) -> np.ndarray:
    """L'extrait prêt à poser dans la voix : grave parasite et souffle coupés, attaque et fin adoucies. Pas de
    traitement « radio » ni d'effacement de grésillements : c'est un document, on l'entend tel qu'il est."""
    seg = segment_path(episode, ln)
    if not seg.exists():
        raise RuntimeError(f"extrait « {ln['parole']} » absent ({seg.name}) : lancer fetch")
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(seg), "-af",
                        "highpass=f=90,lowpass=f=7500,afftdn=nf=-30", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                       capture_output=True, check=True)
    x = np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768
    if len(x) < int(MIN_SECONDS * SR):
        x = read(seg)
    f = int(0.06 * SR)
    x = x.copy(); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    return x


def level_to(x: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """Même niveau que la narration (moyenne quadratique des passages parlés), sans dépasser -1 dBFS."""
    def rms(v):
        e = np.abs(v); loud = v[e > max(1e-4, np.percentile(e, 70) * 0.3)]
        return float(np.sqrt(np.mean(loud ** 2))) if len(loud) else 1e-4
    y = x * (rms(ref) / max(1e-5, rms(x))) * 0.95
    peak = float(np.abs(y).max()) or 1.0
    return y * min(1.0, 0.89 / peak)


def meta_for(plan: dict, key: str) -> dict:
    return (plan.get("paroles") or {}).get(key, {})


def envelope(x: np.ndarray, fps: int = 30) -> np.ndarray:
    """Niveau de la voix image par image (0..1), pour l'onde rouge à l'écran."""
    n = max(1, int(len(x) / SR * fps))
    hop = max(1, len(x) // n)
    e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(n)])
    return np.clip(e / (np.percentile(e, 95) + 1e-9), 0, 1)


def credits_text(credits: dict) -> str:
    """« Paroles d'archives : Haïlé Sélassié, Société des Nations, 30 juin 1936 (Wikimedia Commons, domaine public) »."""
    parts = []
    for k, c in credits.items():
        if k.startswith("parole:"):
            where = ", ".join(x for x in (c.get("ou"), c.get("quand")) if x)
            src = "Wikimedia Commons" if str(c.get("title", "")).startswith("File:") else (c.get("author") or "")
            parts.append(f"{c.get('qui') or '?'}{', ' + where if where else ''} ({', '.join(x for x in (src, c.get('license')) if x)})")
    return ("Paroles d'archives : " + " ; ".join(parts) + ".") if parts else ""


def dump(plan: dict) -> str:
    return json.dumps({k: meta_for(plan, k) for k in {ln["parole"] for ln in lines_of(plan)}}, ensure_ascii=False)
