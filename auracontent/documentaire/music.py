"""Musique composée par le code et mixage d'un documentaire.

Nappes douces et arpège de piano, une progression par chapitre (mineur pour la tension, majeur pour la fin),
un souffle à chaque carton. La voix compresse la musique (sidechain), puis loudnorm à -14 LUFS.
"""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

from .plan import Timeline

SR = 44100
PROG = {"min": [[50, 57, 62, 65], [46, 53, 58, 62], [43, 50, 55, 58], [45, 52, 57, 61]],
        "tension": [[45, 52, 57, 60], [44, 51, 56, 60], [42, 49, 54, 57], [40, 47, 52, 56]],
        "maj": [[48, 55, 60, 64], [45, 52, 57, 60], [41, 48, 53, 57], [43, 50, 55, 59]]}


def hz(m: float) -> float:
    return 440 * 2 ** ((m - 69) / 12)


def _write(path: Path, x: np.ndarray) -> None:
    y = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())


def score(tl: Timeline) -> np.ndarray:
    n = int(SR * tl.dur); t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    moods = tl.plan.get("music", {}).get("moods", {})
    bounds = [0.0] + [c["t0"] for c in tl.cards if c["kind"] == "chapter"] + [tl.dur]
    chapters = [0] + [c["chapter"] for c in tl.cards if c["kind"] == "chapter"]
    last = len(tl.plan["chapters"]) - 1
    step = 2.4                                         # un accord toutes les 2,4 s, arpège en croches lentes
    for (a, b), ch in zip(zip(bounds, bounds[1:]), chapters):
        mood = moods.get(str(ch)) or ("maj" if ch == last else ("tension" if ch % 3 == 2 else "min"))
        prog = PROG[mood]
        k = 0; c = a
        while c < b:
            chord = prog[k % len(prog)]
            i0, i1 = int(c * SR), min(n, int(min(b, c + step) * SR))
            seg = t[i0:i1] - c
            env = np.minimum(1, seg / 0.8) * np.minimum(1, (step - seg).clip(0) / 0.8 + 0.2)
            pad = sum(np.sin(2 * np.pi * hz(m - 12) * seg * (1 + d)) for m in chord[:3] for d in (-0.002, 0.002)) / 6
            out[i0:i1] += 0.10 * env * pad
            for j, m in enumerate(chord + [chord[1] + 12]):        # arpège de piano
                s0 = c + j * step / 5
                if s0 >= b:
                    break
                p0 = int(s0 * SR); L = min(n - p0, int(1.6 * SR))
                if L <= 0:
                    continue
                tt = np.arange(L) / SR
                note = sum(np.sin(2 * np.pi * hz(m) * h * tt) / h ** 1.6 for h in (1, 2, 3)) * np.exp(-tt * 2.6)
                out[p0:p0 + L] += 0.05 * note
            c += step; k += 1
    rng = np.random.default_rng(5)
    for cdx in tl.cards:                                # souffle doux à chaque carton
        p0 = int(cdx["t0"] * SR); L = min(n - p0, int(1.2 * SR))
        if L > 0:
            w = rng.normal(0, 1, L); w = np.convolve(w, np.ones(40) / 40, "same")
            out[p0:p0 + L] += 0.25 * w * np.sin(np.linspace(0, np.pi, L)) ** 2
    fade = int(2.0 * SR); out[-fade:] *= np.linspace(1, 0, fade)
    return out / max(1e-6, np.abs(out).max()) * 0.8


def mix(episode: Path, tl: Timeline) -> Path:
    work = episode / "build"; work.mkdir(exist_ok=True)
    m = work / "music.wav"; _write(m, score(tl))
    out = work / "mix.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(episode / "voice" / "voice.wav"), "-i", str(m),
                    "-filter_complex",
                    "[0:a]aresample=44100,apad,asplit[v1][v2];[1:a]volume=0.30[mu];"
                    "[mu][v1]sidechaincompress=threshold=0.03:ratio=5:attack=40:release=600[md];"
                    "[md][v2]amix=inputs=2:weights=1 1.8:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5[a]",
                    "-map", "[a]", "-t", f"{tl.dur:.3f}", "-ar", "44100", str(out)], check=True)
    return out
