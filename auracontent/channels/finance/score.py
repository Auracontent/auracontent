"""Bande son d'un short « L'éco du jour » : voix + nappe et battement discrets (synthétisés, aucun droit) + effets de
Capital Simple (pop à chaque scène, pièces sur les compteurs), mixés à -14 LUFS sous la voix."""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
SFX = Path(__file__).resolve().parents[3] / "assets" / "finance" / "sfx"
CHORDS = {"calme": [[220, 261.6, 329.6], [174.6, 220, 261.6], [196, 261.6, 329.6], [196, 246.9, 293.7]],
          "tension": [[146.8, 174.6, 220], [155.6, 196, 233.1], [146.8, 174.6, 220], [130.8, 164.8, 196]]}


def _note(f, d, amp, att=0.15):
    t = np.arange(int(d * SR)) / SR
    s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)
    return s * np.minimum(1, t / att) * np.exp(-t * 0.9) * amp


def _kick():
    t = np.arange(int(0.3 * SR)) / SR
    return np.sin(2 * np.pi * np.cumsum(48 + 80 * np.exp(-t * 30)) / SR) * np.exp(-t * 10) * 0.55


def _hat():
    t = np.arange(int(0.04 * SR)) / SR
    return np.random.default_rng(1).standard_normal(len(t)) * np.exp(-t * 90) * 0.05


def _marimba(k: int, d: float = 0.4):
    t = np.arange(int(d * SR)) / SR; w = 2 * np.pi * 440 * 2 ** ((k - 69) / 12)
    return (np.sin(w * t) + 0.35 * np.sin(3.93 * w * t) * np.exp(-t * 32)) * np.exp(-t * 11) * np.minimum(1, t / 0.002)


def pulsation(dur: float, bpm: int = 120) -> np.ndarray:
    """Style suisse : une pulsation régulière (marimba, basse, grosse caisse sourde), sèche, sans nappe."""
    out = np.zeros(int(dur * SR) + 2 * SR); pas = 60 / bpm / 4; n = 0
    motif = (57, None, 60, 64, None, 62, None, 67, 57, None, 60, 65, None, 64, 62, None)

    def add(t, x, g):
        i = int(t * SR); out[i:i + len(x)] += x * g
    while n * pas < dur:
        t, k, mesure = n * pas, motif[n % 16], n // 16; bas = (0, -4, 3, -2)[(mesure // 2) % 4]
        # vidéo longue : la musique respire (plein, marimba seule, basse seule, plein), jamais 10 min à plat
        etat = (0, 1, 0, 2)[(mesure // 12) % 4] if dur > 120 else 0
        if k and etat != 2:
            add(t, _marimba(k + 12), 0.16)
        if n % 8 in (0, 3, 6) and etat != 1:
            add(t, _marimba(33 + bas, 0.3), 0.5)
        if n % 4 == 0 and mesure and etat == 0:
            add(t, _kick(), 0.8)
        if n % 4 == 2 and mesure >= 2 and etat == 0:
            add(t, _hat(), 1.6)
        n += 1
    out = out[: int(dur * SR)]; fo = min(int(0.8 * SR), len(out)); out[-fo:] *= np.linspace(1, 0, fo)
    return out / (np.abs(out).max() or 1) * 0.5


def music(dur: float, mood: str = "calme", bpm: int = 92) -> np.ndarray:
    if mood == "suisse":
        return pulsation(dur)
    out = np.zeros(int(dur * SR) + SR)
    beat = 60 / bpm
    chords = CHORDS.get(mood, CHORDS["calme"])
    b = 0
    while b * beat < dur:
        t0 = b * beat
        i = int(t0 * SR)

        def add(x, i=i):
            j = min(len(out), i + len(x))
            out[i:j] += x[: j - i]

        if b % 4 == 0:
            for f in chords[(b // 4) % 4]:
                add(_note(f, beat * 4.2, 0.07))
        if b % 2 == 0:
            add(_kick())
        add(_hat())
        b += 1
    fo = int(1.5 * SR)
    out = out[: int(dur * SR)]
    out[-fo:] *= np.linspace(1, 0, min(fo, len(out)))
    return out / (np.abs(out).max() or 1) * 0.5


def _write(path: Path, x: np.ndarray) -> None:
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def effets(cues: list[tuple[float, str, float]], dur: float) -> np.ndarray:
    """Tous les bruitages sur une seule piste (une vidéo longue en a des centaines : trop d'entrées pour ffmpeg)."""
    out = np.zeros(int(dur * SR) + SR, np.float32); sons: dict[str, np.ndarray | None] = {}
    for at, name, gain in cues:
        if name not in sons:
            p = SFX / name
            raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(p), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                                 capture_output=True, check=True).stdout if p.exists() else b""
            sons[name] = np.frombuffer(raw, np.int16).astype(np.float32) / 32768 if raw else None
        x = sons[name]; i = max(0, int(at * SR))
        if x is not None and i < len(out):
            j = min(len(out), i + len(x)); out[i:j] += x[: j - i] * gain
    return out


def build(episode: Path, dur: float, lead: float, cues: list[tuple[float, str, float]], mood: str = "calme") -> Path:
    """Écrit build/mix.wav : voix (décalée de `lead`), musique à -22 dB sous la voix, effets aux instants `cues`."""
    work = episode / "build"
    work.mkdir(exist_ok=True)
    mpath = work / "music.wav"
    _write(mpath, music(dur, mood))
    inputs = ["-i", str(episode / "voice" / "voice.wav"), "-i", str(mpath)]
    parts = [f"[0:a]adelay={int(lead * 1000)}|{int(lead * 1000)},aresample={SR}[vo]",
             "[1:a]volume=0.22[mu]"]
    labels = ["[vo]", "[mu]"]
    fx = effets(cues, dur); pic = max(1.0, float(np.abs(fx).max()))      # ramené sous 0 dB dans le fichier, remis à son niveau au mixage
    _write(work / "sfx.wav", fx / pic)
    inputs += ["-i", str(work / "sfx.wav")]
    parts.append(f"[2:a]volume={pic:.4f}[fx]"); labels.append("[fx]")
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,apad,"
                 f"atrim=0:{dur:.3f},loudnorm=I=-14:TP=-1.5:LRA=11[out]")
    out = work / "mix.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(parts), "-map", "[out]",
                    "-ar", str(SR), "-ac", "2", str(out)], check=True)
    return out
