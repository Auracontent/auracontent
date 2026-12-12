"""Voix off dirigée d'un short d'archives.

Le réalisateur écrit dans plan.json la voix Gemini et une consigne de jeu propre à l'histoire, puis, pour chaque
phrase, le temps de silence qui la suit (`pause`) et, s'il le faut, une indication de jeu (`direction`).

Toute la narration part en UNE requête Gemini (quota), phrase par phrase. Le fichier est ensuite découpé aux
silences, chaque phrase est rognée de ses blancs, puis la narration est recomposée avec les pauses du plan :
c'est ce qui donne le temps avant un retournement et le silence après une révélation.

Moteur : Chatterbox Multilingual en principal (voix_chatterbox.py : prises contrôlées, la meilleure gardée) ; si une
phrase reste mauvaise ou si Chatterbox manque, TOUT l'épisode passe en Gemini, voix Orus (ce fichier). Jamais deux
voix dans une vidéo ; le moteur retenu et la raison vont dans voice/moteur.json.
Pas de voix de secours robotique : si Gemini ne répond pas non plus, l'étape échoue et la vidéo n'est pas produite.
Une voix enregistrée à la main remplace les deux : déposer voice/lines/00.wav, 01.wav... (une par phrase).
"""
from __future__ import annotations

import json
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 24000
DEFAULT_VOICE = "Orus"   # voix de la chaîne depuis le 2/12/2026 (ferme, un peu incrédule)
DEFAULT_STYLE = ("French documentary narrator telling a true story. Deep, calm and intimate, never theatrical. "
                 "Unhurried pace with real silences; a short beat before each reveal.")


def _read(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def _write(path: Path, x: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def trim(x: np.ndarray, pad: float = 0.06, floor_db: float = -38) -> np.ndarray:
    """Retire les blancs au début et à la fin d'une phrase (énergie par fenêtres de 10 ms)."""
    hop = int(0.01 * SR)
    n = len(x) // hop
    if n == 0:
        return x
    rms = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    on = np.where(db > max(floor_db, db.max() - 40))[0]
    if len(on) == 0:
        return x
    a = max(0, on[0] * hop - int(pad * SR))
    b = min(len(x), (on[-1] + 1) * hop + int(pad * SR))
    return x[a:b]


def prompt_for(plan: dict, texts: list[str]) -> tuple[str, dict]:
    v = plan.get("voice", {})
    header = [v.get("style") or DEFAULT_STYLE,
              "Read this French narration as one continuous documentary voice-over. "
              "Each numbered line is one sentence: leave a long, clear silence of about one and a half seconds after "
              "every line, and only short breaths inside a line. "
              "Never read the numbers."]
    notes = [f"- Line {i + 1}: {ln['direction']}" for i, ln in enumerate(plan["lines"]) if ln.get("direction")]
    if notes:
        header.append("Delivery per line:\n" + "\n".join(notes))
    body = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(texts))
    speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v.get("name") or DEFAULT_VOICE}}}
    return "\n\n".join(header) + "\n\nTRANSCRIPT TO READ ALOUD (read only this):\n\n" + body, speech


def longest_gaps(total: float, weights: list[float], silences: list[tuple[float, float]],
                 ratio: float = 3.5) -> list[float] | None:
    """Repli quand `split_points` échoue : Gemini marque une pause d'environ une seconde après chaque phrase, donc
    les n-1 silences les plus longs sont les fins de phrases. On les prend, dans l'ordre, et on vérifie que chaque
    morceau a une durée plausible pour la longueur de son texte (entre 1/ratio et ratio fois l'attendu)."""
    n = len(weights)
    if n < 2:
        return []
    inner = [(a, b) for a, b in silences if 0.3 < (a + b) / 2 < total - 0.3]
    if len(inner) < n - 1:
        return None
    cuts = sorted((a + b) / 2 for a, b in sorted(inner, key=lambda s: s[1] - s[0], reverse=True)[: n - 1])
    bounds = [0.0] + cuts + [total]
    per_char = total / sum(weights)
    for w, x0, x1 in zip(weights, bounds, bounds[1:]):
        expected = max(0.4, w * per_char)
        if not (expected / ratio <= x1 - x0 <= expected * ratio):
            return None
    return cuts


MAX_RATE_DEVIATION = 1.6   # débit d'une phrase : entre 1/1,6 et 1,6 fois le débit moyen de la prise


def _speech(bounds: list[float], gaps: dict[float, float]) -> list[float]:
    """Durée parlée de chaque morceau : la moitié de chaque silence de coupe n'est pas de la parole."""
    return [max(0.05, b - a - gaps.get(a, 0) / 2 - gaps.get(b, 0) / 2) for a, b in zip(bounds, bounds[1:])]


def rate_deviation(total: float, weights: list[float], cuts: list[float],
                   silences: list[tuple[float, float]]) -> float:
    """Écart du débit le plus anormal (1 = toutes les phrases au même débit). Une phrase de 41 caractères dite en
    1,3 s (31 car./s, Notre-Dame le 2/12) alors que la prise est à 15 car./s donne ~2 : le découpage est faux."""
    gaps = {(a + b) / 2: b - a for a, b in silences}
    speech = _speech([0.0] + list(cuts) + [total], gaps)
    rate = sum(speech) / sum(weights)
    return max(max(d / max(0.6, w * rate), max(0.6, w * rate) / d) for w, d in zip(weights, speech))


def inner_pauses(text: str) -> int:
    """Respirations attendues DANS une phrase : virgules, deux-points, points-virgules, points de suspension et
    points intérieurs (« Elle a failli disparaître. Elle a couronné un empire. »)."""
    body = text.strip().rstrip(".!?…» ")
    return len(re.findall(r"[,;:]|…|\.\s", body))


def coherent_cuts(total: float, weights: list[float], silences: list[tuple[float, float]],
                  pause_bonus: float = 0.35, inner: list[int] | None = None) -> list[float] | None:
    """Toutes les frontières choisies ENSEMBLE (programmation dynamique) parmi les silences : chaque phrase doit avoir
    un débit proche du débit moyen de la prise, et les vraies pauses (Gemini en marque ~1 s après chaque phrase)
    sont préférées aux respirations dans une phrase. `split_points` plaçait chaque frontière seule, au prorata des
    caractères : une erreur se propageait aux phrases suivantes. `inner` : respirations attendues dans chaque phrase
    (ponctuation) ; un morceau qui contient plus de silences que sa phrase n'a de virgules est pénalisé."""
    n = len(weights)
    if n < 2:
        return []
    cand = sorted(((a + b) / 2, b - a) for a, b in silences if 0.3 < (a + b) / 2 < total - 0.3)
    if len(cand) < n - 1:
        return None
    speech_total = total - sum(L for _, L in cand) * 0.5
    rate = speech_total / sum(weights)
    pos = [0.0] + [m for m, _ in cand] + [total]
    gap = [0.0] + [L for _, L in cand] + [0.0]
    K = len(pos)

    def seg_cost(i: int, j: int, k: int) -> float:
        d = max(0.05, pos[j] - pos[i] - gap[i] / 2 - gap[j] / 2)
        c = float(np.log(d / max(0.6, weights[k] * rate)) ** 2)
        if inner is not None:   # silences laissés DANS le morceau, comparés aux virgules de la phrase
            extra = (j - i - 1) - inner[k]
            c += 0.6 * extra if extra > 0 else 0.15 * -extra
        return c

    INF = float("inf")
    best = [[INF] * K for _ in range(n + 1)]
    back = [[-1] * K for _ in range(n + 1)]
    best[0][0] = 0.0
    for k in range(1, n + 1):
        js = [K - 1] if k == n else range(k, K - 1 - (n - k) + 1)
        for j in js:
            bonus = 0.0 if j == K - 1 else -pause_bonus * float(np.log(max(gap[j], 0.05) / 0.3))
            for i in range(k - 1, j):
                if best[k - 1][i] == INF:
                    continue
                c = best[k - 1][i] + seg_cost(i, j, k - 1) + bonus
                if c < best[k][j]:
                    best[k][j], back[k][j] = c, i
    if best[n][K - 1] == INF:
        return None
    cuts, j = [], K - 1
    for k in range(n, 0, -1):
        j = back[k][j]
        if k > 1:
            cuts.append(pos[j])
    return sorted(cuts)


def cut_points(eng, path: Path, total: float, weights: list[float], inner: list[int] | None = None) -> list[float] | None:
    """Frontières des phrases dans UNE prise Gemini, sans nouvelle requête (le quota TTS est le goulot). Plusieurs
    seuils de silence ; pour chacun, la répartition cohérente (`coherent_cuts`) et l'ancienne (`split_points`). On
    garde la plus régulière, et seulement si aucune phrase n'a un débit invraisemblable : sinon None (la voix est
    refusée plutôt que publiée avec des sous-titres décalés)."""
    tried = []
    for min_silence, noise_db in ((0.25, -35), (0.18, -35), (0.12, -32)):
        silences = eng.detect_silences(str(path), noise_db=noise_db, min_silence=min_silence)
        for cuts in (coherent_cuts(total, weights, silences, inner=inner), eng.split_points(total, weights, silences),
                     longest_gaps(total, weights, silences)):
            if cuts is not None and len(cuts) == len(weights) - 1:
                tried.append((rate_deviation(total, weights, cuts, silences), cuts))
    if not tried:
        return None
    dev, cuts = min(tried, key=lambda x: x[0])
    print(f"   découpage : écart de débit maximal {dev:.2f} (limite {MAX_RATE_DEVIATION})")
    return cuts if dev <= MAX_RATE_DEVIATION else None


HOP = 0.01            # enveloppe d'énergie : fenêtres de 10 ms
SNAP_SILENCE = 0.8    # une coupe va au vrai silence le plus proche dans cette fenêtre (s)
SNAP_QUIET = 0.4      # sinon au creux d'énergie le plus proche dans cette fenêtre (s)
LOUD_DB = 12          # une coupe à moins de 12 dB sous la parole tombe sur un mot


def envelope(x: np.ndarray) -> np.ndarray:
    """Énergie en dB par fenêtre de 10 ms."""
    hop = int(HOP * SR); n = max(1, len(x) // hop)
    return 20 * np.log10(np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1)) + 1e-9)


def speech_level(env: np.ndarray) -> float:
    """Niveau typique de la parole : médiane des fenêtres actives (à moins de 40 dB du maximum)."""
    act = env[env > env.max() - 40]
    return float(np.median(act)) if len(act) else float(env.max())


def snap(cut: float, env: np.ndarray, silences: list[tuple[float, float]]) -> float:
    """Recolle une coupe approximative sur le vrai silence le plus proche (milieu), sinon sur le creux d'énergie le
    plus bas à ±0,4 s : une coupe ne doit jamais tomber au milieu d'un mot."""
    near = [((a + b) / 2, b - a) for a, b in silences if abs((a + b) / 2 - cut) <= SNAP_SILENCE]
    if near:
        return min(near, key=lambda m: abs(m[0] - cut) - 0.3 * m[1])[0]
    i0 = max(0, int((cut - SNAP_QUIET) / HOP)); i1 = min(len(env), int((cut + SNAP_QUIET) / HOP) + 1)
    if i1 <= i0:
        return cut
    w = env[i0:i1] + 3.0 * np.abs(np.arange(i0, i1) * HOP - cut)   # le plus bas, à distance égale le plus proche
    return (i0 + int(np.argmin(w)) + 0.5) * HOP


def loud_cuts(cuts: list[float], env: np.ndarray) -> list[int]:
    """Indices des coupes qui tombent sur de la parole (énergie à ±20 ms proche du niveau de la parole)."""
    level = speech_level(env)
    bad = []
    for k, c in enumerate(cuts):
        i = int(c / HOP); seg = env[max(0, i - 2): i + 3]
        if len(seg) and seg.max() > level - LOUD_DB:
            bad.append(k)
    return bad


def split_take(eng, full: Path, total: float, texts: list[str], out: Path) -> list[float] | None:
    """Frontières des phrases dans la prise. Deux estimations : l'alignement mot à mot (WhisperX, align.py) et le
    découpage par silences (`cut_points`). Chaque coupe est ensuite RECOLLÉE au vrai silence le plus proche (`snap`) :
    WhisperX dit à peu près où finit la phrase, le son dit où couper. On garde l'estimation dont aucune coupe ne tombe
    sur un mot ; si les deux en coupent un, None (la voix est refusée plutôt que publiée coupée).
    Malpasset (2/12) : l'alignement seul, sur 50 s d'un bloc, coupait « …une loi autorise à épouser » en plein mot."""
    from . import align
    weights = [len(t) for t in texts]
    env = envelope(_read(full))
    silences = eng.detect_silences(str(full), noise_db=-35, min_silence=0.12) if eng is not None else []
    candidates = []
    res = align.cuts(full, [align.clean_for_alignment(t) for t in texts])
    if res is not None:
        cuts, words = res
        (out / "words_raw.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
        candidates.append(("alignement WhisperX", cuts))
    sil = cut_points(eng, full, total, weights, [inner_pauses(t) for t in texts])
    if sil is not None:
        candidates.append(("silences", sil))
    best = None
    for name, cuts in candidates:
        snapped = [snap(c, env, silences) for c in cuts]
        if any(b <= a + 0.2 for a, b in zip([0.0] + snapped, snapped + [total])):
            print(f"   découpage {name} : coupes trop proches après recollage, écarté"); continue
        bad = loud_cuts(snapped, env)
        moved = max((abs(a - b) for a, b in zip(cuts, snapped)), default=0.0)
        print(f"   découpage {name} : {len(bad)} coupe(s) sur un mot, recollage maximal {moved:.2f} s")
        if not bad:
            return snapped
        if best is None or len(bad) < best[0]:
            best = (len(bad), name, [k + 1 for k in bad])
    if best:
        print(f"   ❌ toutes les découpes tombent sur un mot (meilleure : {best[1]}, après les phrases {best[2]})")
    return None


def generate_lines(plan: dict, out: Path, attempts: int = 2) -> list[np.ndarray]:
    """Une requête Gemini pour toute la narration, découpée en phrases. Lève une erreur sans voix de secours."""
    from auracontent.services.audios.audio import AudioEngine, audio_duration

    eng = AudioEngine({"engines": ["gemini"], "gemini": {}, "pronunciation": plan.get("pronunciation", {})},
                      output_dir=str(out))
    if "gemini" not in eng.engines:
        raise RuntimeError("GEMINI_API_KEY absent : pas de voix (aucune voix de secours robotique).")
    texts = [eng.prepare_text(ln.get("say") or ln["text"]) for ln in plan["lines"]]
    prompt, speech = prompt_for(plan, texts)
    for k in range(attempts):
        full = out / f"gemini_{k}.wav"
        eng._gemini_request(prompt, speech, full)
        total = audio_duration(str(full))
        cuts = split_take(eng, full, total, texts, out)
        if cuts is not None:
            x = _read(full)
            bounds = [0.0] + cuts + [total]
            return [trim(x[int(a * SR):int(b * SR)]) for a, b in zip(bounds, bounds[1:])]
        print(f"   découpage aux silences impossible (essai {k + 1}/{attempts})")
    raise RuntimeError("la voix Gemini ne se découpe pas en phrases : relancer, ou raccourcir les phrases.")


REFERENCE_TEXT = ("En 1892, une colonne française entre dans Abomey, capitale du royaume du Dahomey. "
                  "Le roi met le feu à son propre palais, et refuse de se rendre.")


def gemini_reference(plan: dict, path: Path) -> None:
    """Une phrase d'Orus (Gemini), environ 10 s : la voix que Chatterbox clone tant que la chaîne n'a pas la sienne."""
    from auracontent.services.audios.audio import AudioEngine
    eng = AudioEngine({"engines": ["gemini"], "gemini": {}}, output_dir=str(path.parent))
    if "gemini" not in eng.engines:
        raise RuntimeError("GEMINI_API_KEY absent : pas de voix de référence pour Chatterbox")
    mini = {"voice": {"name": plan.get("voice", {}).get("name") or DEFAULT_VOICE,
                      "style": "French documentary narrator, calm, deep and warm, natural pace."},
            "lines": [{"text": REFERENCE_TEXT}]}
    prompt, speech = prompt_for(mini, [REFERENCE_TEXT])
    raw = path.with_suffix(".raw.wav")
    eng._gemini_request(prompt, speech, raw)
    _write(path, trim(_read(raw)))


def synthesize(plan: dict, out: Path) -> list[np.ndarray]:
    """Chatterbox contrôlé, sinon Gemini (Orus) pour tout l'épisode."""
    from . import voix_chatterbox as cbx
    cfg = cbx.settings(plan)
    if cfg["moteur"] == "chatterbox":
        from auracontent.services.audios.audio import AudioEngine
        prep = AudioEngine({"engines": [], "pronunciation": plan.get("pronunciation", {})}, output_dir=str(out))
        texts = [prep.prepare_text(ln.get("say") or ln["text"]) for ln in plan["lines"]]
        try:
            pieces, _ = cbx.generate(plan, texts, out, cfg, _read, lambda p: gemini_reference(plan, p))
            print("   voix : Chatterbox (contrôle qualité passé)")
            return pieces
        except cbx.VoixRefusee as e:
            if cfg.get("secours") != "gemini":
                raise RuntimeError(f"voix Chatterbox refusée, pas de secours : {e}") from e
            print(f"   ⚠️ Chatterbox refusé ({e}) : tout l'épisode passe en Gemini (Orus)")
            reason = str(e)
    else:
        reason = "moteur gemini choisi"
    pieces = generate_lines(plan, out)
    prev = {}
    if (out / "moteur.json").exists():
        prev = json.loads((out / "moteur.json").read_text(encoding="utf-8"))
    (out / "moteur.json").write_text(json.dumps({"moteur": "gemini", "voix": plan.get("voice", {}).get("name") or DEFAULT_VOICE,
                                                 "raison": reason, "chatterbox": prev or None},
                                                ensure_ascii=False, indent=1), encoding="utf-8")
    return pieces


def build(episode: Path) -> dict:
    """Écrit voice/voice.wav et voice/timing.json à partir de plan.json."""
    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    out = episode / "voice"
    out.mkdir(exist_ok=True)
    manual = sorted((out / "lines").glob("*.wav")) if (out / "lines").is_dir() else []
    if manual:
        if len(manual) != len(plan["lines"]):
            raise RuntimeError(f"{len(manual)} fichiers dans voice/lines pour {len(plan['lines'])} phrases")
        pieces = [trim(_read(p)) for p in manual]
    else:
        pieces = synthesize(plan, out)
    tempo = float(plan.get("voice", {}).get("tempo", 1.0))
    seq, lines, t = [], [], 0.0
    default_pause = float(plan.get("voice", {}).get("pause", 0.35))
    for i, (ln, x) in enumerate(zip(plan["lines"], pieces)):
        if len(x) < int(0.2 * SR):
            raise RuntimeError(f"phrase {i} vide ou trop courte dans la voix : « {ln['text'][:40]} »")
        if tempo != 1.0:
            x = _tempo(x, tempo)
        f = int(0.015 * SR)
        x = x.copy(); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
        lines.append({"t0": round(t, 3), "t1": round(t + len(x) / SR, 3), "text": ln["text"]})
        seq.append(x); t += len(x) / SR
        pause = float(ln.get("pause", default_pause))
        if ln is not plan["lines"][-1]:
            seq.append(np.zeros(int(pause * SR))); t += pause
    _write(out / "voice.wav", np.concatenate(seq))
    timing = {"duration": round(t, 3), "lines": lines}
    (out / "timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"   voix : {len(lines)} phrases, {t:.1f} s")
    return timing


def _tempo(x: np.ndarray, factor: float) -> np.ndarray:
    """Ralentit (<1) ou accélère (>1) sans changer la hauteur (ffmpeg atempo)."""
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", f"atempo={factor}", "-f", "s16le", "-"],
                       input=(np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768
