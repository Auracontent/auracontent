"""Voix de secours de la chaîne : Chatterbox Multilingual, avec contrôle qualité (la voix principale est Gemini Orus,
voice.py ; on peut inverser avec `voix.moteur: chatterbox` dans config/channels/frontieres.yaml).

Chatterbox clone la voix de la chaîne : assets/frontieres/voix/reference.wav (une vraie voix, avec son accord) ou,
à défaut, orus_reference.wav (un extrait d'Orus gardé automatiquement après une voix Gemini réussie). Sans l'une ni
l'autre, il refuse : sa voix intégrée est anglophone. Chatterbox lit chaque phrase en plusieurs prises (`prises`, 2 par défaut) dans son propre environnement Python
(`chatterbox_tts.py`, variable CHATTERBOX_PYTHON). Chaque prise passe un contrôle :

- durée cohérente avec le texte (une phrase coupée ou qui se met à babiller sort de la fourchette) ;
- pas de silence parasite au milieu, pas de saturation, un niveau de voix normal ;
- alignement mot à mot sur le texte (WhisperX, align.py) : score moyen suffisant, aucun mot inaudible, rien après
  le dernier mot (une fin bredouillée est coupée net au dernier mot, au-delà la prise est refusée).

On garde la meilleure prise de chaque phrase ; les phrases sans prise valable sont relues (`tours`, 3 au plus), avec
d'autres graines. Les prises gardées sont mises au même niveau, filtrées (grave parasite) et adoucies aux bords :
c'est ce qui fait une seule voix posée plutôt que des phrases collées.

Si une phrase reste mauvaise, si Chatterbox manque, plante ou dépasse le temps permis, la voix est refusée (voice.py
passe alors à l'autre moteur, ou s'arrête) : jamais deux voix dans une même vidéo. Le moteur retenu et la raison
vont dans voice/moteur.json.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

SR = 24000
SCRIPT = Path(__file__).with_name("chatterbox_tts.py")

DEFAULTS = {
    "moteur": "gemini",           # voix principale : Gemini, voix Orus (voice.py)
    "secours": "chatterbox",      # si Gemini ne répond pas (quota, panne) : Chatterbox contrôlé
    "reference": "frontieres/voix/reference.wav",   # sous assets/ : 10 s de la voix de la chaîne (avec son accord)
    "reference_secours": "frontieres/voix/orus_reference.wav",   # extrait d'Orus gardé après une voix Gemini
    "langue": "fr",
    "prises": 2,                  # prises par phrase, on garde la meilleure
    "tours": 3,                   # relectures au plus pour les phrases refusées
    "exaggeration": 0.45,         # expressivité : 0,5 neutre ; plus bas = plus posé
    "cfg_weight": 0.3,            # rythme : plus bas = plus lent et naturel pour un récit
    "temperature": 0.75,
    "delai_min": 45,              # au-delà, Chatterbox est abandonné pour Gemini
    "cps_min": 9.0, "cps_max": 19.0,   # caractères prononcés par seconde de parole acceptés
    "silence_max": 0.75,          # silence parasite au milieu d'une phrase (s)
    "score_min": 0.45,            # score moyen d'alignement WhisperX
    "mot_min": 0.08,              # score d'un mot sous lequel il est jugé inaudible
    "queue_max": 0.6,             # son après le dernier mot (s) au-delà duquel la prise est refusée
}


class VoixRefusee(RuntimeError):
    """Chatterbox n'a pas donné une voix assez propre : l'épisode passe en secours."""


def settings(plan: dict) -> dict:
    """Réglages de voix : défauts < section `voix` de config/channels/frontieres.yaml < `voice.chatterbox` du plan."""
    from auracontent.channels.config import load_channel_config
    cfg = dict(DEFAULTS)
    try:
        cfg.update(load_channel_config("frontieres").get("voix") or {})
    except FileNotFoundError:
        pass
    v = plan.get("voice", {})
    if v.get("engine"):
        cfg["moteur"] = v["engine"]
    cfg.update(v.get("chatterbox") or {})
    return cfg


# ---------- contrôle d'une prise ----------
def spoken_chars(text: str) -> int:
    from .align import spell_numbers
    return len(re.sub(r"[^\w]", "", spell_numbers(text)))


def trim_bounds(x: np.ndarray, floor_db: float = -40) -> tuple[int, int]:
    """Début et fin de la parole (fenêtres de 10 ms au-dessus du seuil)."""
    n = int(0.01 * SR)
    if len(x) < n:
        return 0, len(x)
    e = np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1) + 1e-12)
    loud = np.where(20 * np.log10(e / (e.max() + 1e-12)) > floor_db)[0]
    if not len(loud):
        return 0, 0
    return int(loud[0] * n), int((loud[-1] + 1) * n)


def longest_inner_silence(x: np.ndarray, floor_db: float = -38) -> float:
    n = int(0.01 * SR)
    a, b = trim_bounds(x)
    seg = x[a:b]
    if len(seg) < n:
        return 0.0
    e = np.sqrt(np.mean(seg[: len(seg) // n * n].reshape(-1, n) ** 2, axis=1) + 1e-12)
    quiet = 20 * np.log10(e / (e.max() + 1e-12)) < floor_db
    best = run = 0
    for q in quiet:
        run = run + 1 if q else 0
        best = max(best, run)
    return best * n / SR


def acoustic_problems(x: np.ndarray, text: str, cfg: dict) -> list[str]:
    """Défauts mesurables sans modèle : durée, silence au milieu, saturation, niveau."""
    a, b = trim_bounds(x)
    dur = (b - a) / SR
    if dur < 0.3:
        return ["prise vide"]
    probs = []
    cps = spoken_chars(text) / dur
    if cps > cfg["cps_max"]:
        probs.append(f"trop rapide ou phrase coupée ({cps:.1f} car./s)")
    if cps < cfg["cps_min"]:
        probs.append(f"trop lente ou babillage ({cps:.1f} car./s)")
    if (sil := longest_inner_silence(x)) > cfg["silence_max"]:
        probs.append(f"silence de {sil:.2f} s au milieu")
    if np.mean(np.abs(x) > 0.99) > 0.001:
        probs.append("saturation")
    if np.sqrt(np.mean(x[a:b] ** 2)) < 0.01:
        probs.append("voix trop faible")
    return probs


def alignment_check(wav: Path, text: str, cfg: dict) -> tuple[list[str], float | None, float | None]:
    """(défauts, score moyen, fin du dernier mot en s) par alignement WhisperX ; (« [], None, None ») sans WhisperX."""
    from . import align
    words = align.align_words(wav, [align.clean_for_alignment(text)])
    if words is None:
        return [], None, None
    # seulement les vrais mots : un signe de ponctuation seul (« . ») n'a pas de son, son score bas ne veut rien dire
    words = [w for w in words if re.search(r"\w", w.get("word", ""))]
    scores = [w["score"] for w in words if isinstance(w.get("score"), (int, float))]
    if not scores:
        return [], None, None
    mean = sum(scores) / len(scores)
    probs = []
    if mean < cfg["score_min"]:
        probs.append(f"mots mal prononcés (score {mean:.2f})")
    weak = [w["word"] for w in words if isinstance(w.get("score"), (int, float)) and w["score"] < cfg["mot_min"]]
    if weak:
        probs.append(f"mot(s) inaudible(s) : {', '.join(weak[:3])}")
    ends = [w["end"] for w in words if w.get("end") is not None]
    return probs, mean, (max(ends) if ends else None)


def judge(path: Path, text: str, cfg: dict, read) -> dict:
    """Note une prise : {"ok", "problemes", "score", "audio"} ; coupe net une fin bredouillée après le dernier mot."""
    x = read(path)
    probs = acoustic_problems(x, text, cfg)
    score = None
    if not probs:
        aprobs, score, last = alignment_check(path, text, cfg)
        probs += aprobs
        if last is not None:
            _, b = trim_bounds(x)
            tail = b / SR - last
            if tail > cfg["queue_max"]:
                probs.append(f"{tail:.1f} s de son après le dernier mot")
            elif tail > 0.15:                     # petit bredouillis final : coupé au dernier mot
                x = x[: int((last + 0.12) * SR)]
    a, b = trim_bounds(x)
    dur = max(1e-3, (b - a) / SR)
    rate = spoken_chars(text) / dur
    mid = (cfg["cps_min"] + cfg["cps_max"]) / 2
    quality = (score if score is not None else 0.6) - 0.02 * abs(rate - mid)
    return {"ok": not probs, "problemes": probs, "score": round(quality, 3), "audio": x}


# ---------- génération ----------
def chatterbox_python() -> str:
    py = os.environ.get("CHATTERBOX_PYTHON", "")
    if not py or not Path(py).exists():
        raise VoixRefusee("Chatterbox n'est pas installé (CHATTERBOX_PYTHON absent)")
    return py


def reference(cfg: dict) -> Path:
    """Voix à cloner : celle de la chaîne, sinon l'extrait d'Orus ; VoixRefusee sans l'une ni l'autre."""
    from config.settings import ASSETS_DIR
    for key in ("reference", "reference_secours"):
        ref = ASSETS_DIR / cfg[key]
        if ref.exists():
            return ref
    raise VoixRefusee(f"pas de voix à cloner ({cfg['reference']} ni {cfg['reference_secours']})")


def run_takes(texts: dict[int, str], cfg: dict, ref: Path, work: Path, rnd: int, deadline: float) -> None:
    """Fait lire `prises` fois chaque phrase de `texts` (indice -> texte) ; fichiers work/<tour>_<prise>/<ii>.wav."""
    py = chatterbox_python()
    jobs = []
    for k in range(int(cfg["prises"])):
        d = work / f"{rnd}_{k}"
        jobs.append((d, {"texts": list(texts.values()), "out_dir": str(d), "language": cfg["langue"],
                         "reference": str(ref), "exaggeration": cfg["exaggeration"], "cfg_weight": cfg["cfg_weight"],
                         "temperature": cfg["temperature"], "seed": 1000 * rnd + 97 * k + 7}))
    for d, job in jobs:                           # une prise après l'autre (un seul modèle en mémoire)
        left = deadline - time.time()
        if left <= 0:
            raise VoixRefusee(f"Chatterbox dépasse {cfg['delai_min']} min")
        d.mkdir(parents=True, exist_ok=True)
        (d / "job.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        try:
            subprocess.run([py, str(SCRIPT), str(d / "job.json")], check=True, timeout=left)
        except subprocess.TimeoutExpired as e:
            raise VoixRefusee(f"Chatterbox dépasse {cfg['delai_min']} min") from e
        except subprocess.CalledProcessError as e:
            raise VoixRefusee(f"Chatterbox a planté (code {e.returncode})") from e


def highpass(x: np.ndarray, hz: int = 80) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", f"highpass=f={hz}", "-f", "s16le", "-"],
                       input=(np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768


def even_out(pieces: list[np.ndarray]) -> list[np.ndarray]:
    """Même niveau pour toutes les phrases (médiane), grave parasite coupé (80 Hz), bords adoucis."""
    levels = [np.sqrt(np.mean(p ** 2)) + 1e-9 for p in pieces]
    target = float(np.median(levels))
    out = []
    for p, lv in zip(pieces, levels):
        y = highpass(p * min(4.0, target / lv))
        f = min(len(y) // 4, int(0.02 * SR))
        if f:
            y = y.copy(); y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
        out.append(np.clip(y, -0.98, 0.98).astype(np.float32))
    return out


def generate(plan: dict, texts: list[str], out: Path, cfg: dict, read) -> tuple[list[np.ndarray], dict]:
    """Phrases lues par Chatterbox et contrôlées, ou VoixRefusee. Renvoie (phrases, rapport)."""
    t0 = time.time()
    deadline = t0 + 60 * float(cfg["delai_min"])
    chatterbox_python()
    ref = reference(cfg)
    work = out / "chatterbox"
    best: dict[int, dict] = {}
    todo = dict(enumerate(texts))
    report = {"moteur": "chatterbox", "reference": str(ref), "phrases": {}}
    for rnd in range(int(cfg["tours"])):
        if not todo:
            break
        print(f"   chatterbox, tour {rnd + 1} : {len(todo)} phrase(s) x {cfg['prises']} prises")
        run_takes(todo, cfg, ref, work, rnd, deadline)
        for k in range(int(cfg["prises"])):
            for j, i in enumerate(todo):
                f = work / f"{rnd}_{k}" / f"{j:02d}.wav"
                if not f.exists():
                    continue
                v = judge(f, texts[i], cfg, read)
                report["phrases"].setdefault(str(i), []).append({"prise": f"{rnd}_{k}", "ok": v["ok"],
                                                                "score": v["score"], "problemes": v["problemes"]})
                if v["ok"] and (i not in best or v["score"] > best[i]["score"]):
                    best[i] = v
        todo = {i: t for i, t in todo.items() if i not in best}
    report["duree_s"] = round(time.time() - t0)
    if todo:
        last = {i: report["phrases"].get(str(i), [{}])[-1].get("problemes", ["pas de prise"]) for i in todo}
        report["refus"] = {str(i): p for i, p in last.items()}
        (out / "moteur.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        detail = "; ".join(f"phrase {i} : {', '.join(p)}" for i, p in list(last.items())[:3])
        raise VoixRefusee(f"{len(todo)} phrase(s) sans prise propre après {cfg['tours']} tours ({detail})")
    print(f"   chatterbox : {len(texts)} phrases propres en {report['duree_s']} s", file=sys.stderr)
    from .voice import trim
    report["phrases_gardees"] = {str(i): best[i]["score"] for i in range(len(texts))}
    (out / "moteur.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return even_out([trim(best[i]["audio"]) for i in range(len(texts))]), report
