"""Musique composée, bruitages et mixage d'un short d'archives d'« Avant les Frontières ».

La musique est inspirée des musiques d'Afrique de l'Ouest, entièrement synthétisée ici (aucun enregistrement, aucun
droit d'auteur) : kora (harpe à 21 cordes, ostinato en boucle), balafon (xylophone de bois et son bourdonnement),
djembé et shekere (calebasse) sur une mesure à 12/8, tama (tambour parlant) pour le battement et les transitions,
basse grave en bourdon. Rien de la musique de « C'est arrivé ici » (nappes et piano en mineur).

plan.json, section "music" (bornes = références de temps, voir timeline.py) :
  "sections": [[début, fin, mode, pas_s, intensité], ...]
      mode : "mineur" (dorien), "majeur", "sauta" (lydien, couleur des koras mandingues) ; anciens noms acceptés
      ("Am"/"Dm" -> mineur, "Dmaj" -> majeur). pas_s : durée d'un cycle de kora (2 mesures). intensité (défaut 1) :
      0 kora seule, douce ; 1 + shekere ; 2 + djembé ; 3 + balafon et tama.
      HORS des sections : pas de musique du tout (la voix et le souffle de pièce). C'est ce qui sert au format long :
      musique à l'ouverture, aux changements de chapitre et au sommet de l'histoire, silence sous l'exposé.
  "pulse":  [[début, fin, période_s, note_midi], ...]   battement grave de tama
  "rise":   [[début, fin], ...]                          montée : kora qui s'accélère vers l'aigu, shekere en roulement
  "drone":  [[début, fin], ...]                          bourdon grave (après un choc)
  "hits":   [[instant, force_0_1], ...]                  impacts (retournement, révélation)
Ajoutés d'office : un coup de tama sur chaque tampon, un souffle à chaque changement de plan, un impact final.
Mixage : musique sous la voix avec compression par la voix (sidechain), loudnorm puis limiteur : ~ -14 LUFS.
"""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

from .timeline import LEAD_IN, Timeline

SR = 44100
# Place pour la voix : la musique est adoucie au-dessus de 5,5 kHz et creusée autour de 2,8 kHz (là où se comprend
# la voix), avant d'être glissée dessous.
MUSIC_LEVEL = 0.24     # avant : 0,42 (12/12 : « musique trop forte ») ; la voix l'abaisse encore quand elle parle
MUSIC_EQ = "lowpass=f=5500,equalizer=f=2800:t=q:w=1.4:g=-5,equalizer=f=220:t=q:w=1:g=1.5"
ROOT = 50                                    # ré grave : la tonique de la chaîne
MODES = {"mineur": [0, 2, 3, 5, 7, 9, 10], "majeur": [0, 2, 4, 5, 7, 9, 11], "sauta": [0, 2, 4, 6, 7, 9, 11]}
ALIAS = {"Am": "mineur", "Dm": "mineur", "Dmaj": "majeur", "minor": "mineur", "major": "majeur"}
# Ostinato de kora sur 12 temps (12/8), deux mesures : degrés de la gamme (None = silence). Le pouce tient la basse,
# l'index brode au-dessus, la 2e mesure se pose sur un autre degré (le « cycle » de la kora).
# Trois ostinatos, un par section (à la suite) : la musique change de figure quand l'histoire change de moment.
KORAS = [
    [[0, 4, 2, 7, 4, 9, 0, 4, 2, 7, 11, 9], [-2, 3, 1, 6, 3, 8, -2, 3, 5, 6, 3, 8]],
    [[0, 2, 4, 2, 7, 4, 0, 2, 4, 9, 7, 4], [-3, 1, 2, 1, 6, 2, -3, 1, 2, 8, 6, 2]],
    [[0, 7, 4, 9, 7, 11, 2, 7, 4, 9, 7, 4], [-1, 6, 3, 8, 6, 10, 1, 6, 3, 8, 6, 3]],
]
KORA = KORAS[0]
BALAFON = [[7, None, 9, 7, None, 4, 7, None, 9, 11, 9, 7], [6, None, 8, 6, None, 3, 5, None, 6, 8, 6, 5]]
# Djembé 12/8 : B basse, T tonique, S claqué ; shekere : x
DJEMBE = "B..T.TS.TT.S"
SHEKERE = "x.xx.xx.xx.x"


def hz(m: float) -> float:
    return 440 * 2 ** ((m - 69) / 12)


TONIQUES = {"ré": 0, "mi": 2, "fa": 3, "sol": 5, "la": 7, "do": -2}
_root = ROOT


def episode_key(plan: dict) -> tuple[int, int]:
    """(tonique, décalage des ostinatos) de l'épisode : `music.tonique` (« ré », « sol »…) ou tirés du titre, pour
    que deux vidéos ne jouent pas la même musique."""
    import zlib
    seed = zlib.crc32((plan.get("title") or plan.get("end_title") or "").encode("utf-8"))
    ton = (plan.get("music") or {}).get("tonique")
    offs = sorted(TONIQUES.values())
    root = ROOT + (TONIQUES[ton] if ton in TONIQUES else offs[seed % len(offs)])
    return root, seed % 3


def note(mode: str, degree: int, octave: int = 0) -> int:
    sc = MODES[mode]
    o, d = divmod(degree, len(sc))
    return _root + 12 * (octave + o) + sc[d]


class Synth:
    """Instruments, en numpy vectorisé (aucune boucle par échantillon)."""

    def __init__(self, seed: int = 5):
        self.rng = np.random.default_rng(seed)

    def _t(self, dur):
        return np.arange(int(dur * SR)) / SR

    def lp(self, x, k):
        c = np.cumsum(np.concatenate([[0], x])); y = (c[k:] - c[:-k]) / k
        return np.concatenate([y, np.zeros(len(x) - len(y))])

    def kora(self, f, amp, dur=2.2):
        """Corde pincée : harmoniques qui s'éteignent d'autant plus vite qu'elles sont aiguës, attaque de l'ongle."""
        t = self._t(dur)
        s = sum(h ** -1.6 * np.sin(2 * np.pi * f * h * (1 + 0.0004 * h * h) * t + h)
                * np.exp(-t * (1.4 + 2.2 * h)) for h in range(1, 8))
        pluck = self.lp(self.rng.normal(0, 1, len(t)), 12) * np.exp(-t * 120) * 0.12
        return amp * (s + pluck) * np.minimum(1, t * 400)

    def balafon(self, f, amp, dur=1.0):
        """Lame de bois : partiels inharmoniques (1 ; 3,9 ; 9,2), et le bourdonnement de la calebasse (mirliton)."""
        t = self._t(dur)
        s = (np.sin(2 * np.pi * f * t) * np.exp(-t * 7) + 0.35 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 22)
             + 0.12 * np.sin(2 * np.pi * f * 9.2 * t) * np.exp(-t * 45))
        buzz = 1 + 0.35 * np.sign(np.sin(2 * np.pi * f * 0.5 * t)) * np.exp(-t * 12)
        return amp * s * buzz * np.minimum(1, t * 800)

    def drum(self, kind, amp):
        t = self._t(0.45)
        noise = self.rng.normal(0, 1, len(t))
        if kind == "B":                         # basse : peau grave qui descend
            f = 85 * (1 - 0.35 * np.minimum(1, t / 0.12))
            return amp * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)
        if kind == "T":                         # tonique : son rond
            return amp * 0.7 * (np.sin(2 * np.pi * 300 * t) * np.exp(-t * 24) + 0.12 * self.lp(noise, 10) * np.exp(-t * 45))
        if kind == "S":                         # claqué : sec, brillant
            return amp * 0.3 * (self.lp(noise, 3) - self.lp(noise, 14)) * np.exp(-t * 60)
        if kind == "x":                         # shekere : perles sur la calebasse
            return amp * 0.18 * (self.lp(noise, 2) - self.lp(noise, 8)) * np.exp(-t * 38) * np.minimum(1, t * 300)
        raise ValueError(kind)

    def tama(self, f, amp, dur=0.7, bend=0.35):
        """Tambour parlant : la note glisse vers le grave quand on relâche les cordes."""
        t = self._t(dur)
        ff = f * (1 + bend * np.exp(-t * 9))
        return amp * (np.sin(2 * np.pi * np.cumsum(ff) / SR) * np.exp(-t * 6)
                      + 0.2 * self.lp(self.rng.normal(0, 1, len(t)), 8) * np.exp(-t * 60))

    def bass(self, f, dur, amp, att=1.5):
        t = self._t(max(0.1, dur))
        s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t + 1) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
        return amp * s * np.minimum(1, t / att) * np.minimum(1, np.maximum(0, dur - t) / att)

    def hit(self, f=40, dur=2.5, amp=0.5):
        t = self._t(dur)
        return amp * (np.sin(2 * np.pi * f * t * (1 - 0.25 * t)) * np.exp(-t * 2.2)
                      + 0.5 * self.lp(self.rng.normal(0, 1, len(t)), 30) * np.exp(-t * 14))

    def whoosh(self, dur=0.7, amp=0.07):
        m = int(dur * SR)
        return amp * self.lp(self.rng.normal(0, 1, m), 14) * np.sin(np.linspace(0, np.pi, m)) ** 2


def compose(tl: Timeline, shot_starts: list[float], stamp_times: list[float]) -> tuple[np.ndarray, np.ndarray]:
    """(musique, bruitages) mono 44,1 kHz sur toute la durée de la vidéo."""
    global _root
    _root, shift = episode_key(tl.plan)
    sy = Synth()
    D = tl.dur; n = int(SR * D); t = np.arange(n) / SR
    mus, sfx, gate = np.zeros(n), np.zeros(n), np.zeros(n)

    def put(b, t0, s):
        i = int(t0 * SR); a = max(0, -i); j = min(n, i + len(s))
        if j > max(0, i):
            b[max(0, i):j] += s[a:a + j - max(0, i)]

    M = tl.plan.get("music", {})
    for si, sec in enumerate(M.get("sections", [["0", "fin", "mineur", 4.0, 1]])):
        kora = KORAS[(si + shift) % len(KORAS)]
        a, b, mode, step = sec[:4]
        level = int(sec[4]) if len(sec) > 4 else 1
        mode = ALIAS.get(mode, mode if mode in MODES else "mineur")
        t0, t1 = tl.t(a), tl.t(b)
        i0, i1 = int(t0 * SR), int(min(D, t1) * SR)
        gate[i0:i1] = 1
        bar = float(step) / 2; tick = bar / 12; k = 0; tt = t0
        while tt < t1 - 0.2:
            cyc = k % 2
            put(mus, tt, sy.bass(hz(note(mode, kora[cyc][0], -1)), bar + 0.6, 0.05, att=0.4))
            for j in range(12):
                tj = tt + j * tick
                if tj >= t1 - 0.15:
                    break
                deg = kora[cyc][j]
                put(mus, tj, sy.kora(hz(note(mode, deg, 1 if j % 3 else 0)), 0.05 if j % 3 else 0.065))
                if level >= 1 and SHEKERE[j] == "x":
                    put(mus, tj, sy.drum("x", 0.05 + 0.02 * (j % 3 == 0)))
                if level >= 2 and DJEMBE[j] != ".":
                    put(mus, tj, sy.drum(DJEMBE[j], 0.09))
                if level >= 3 and BALAFON[cyc][j] is not None:
                    put(mus, tj, sy.balafon(hz(note(mode, BALAFON[cyc][j], 1)), 0.05))
            if level >= 3 and cyc == 1:
                put(mus, tt + 9 * tick, sy.tama(hz(55), 0.07, bend=0.5))
            tt += bar; k += 1
    for a, b, per, midi in M.get("pulse", []):
        gate[int(tl.t(a) * SR):int(tl.t(b) * SR)] = 1
        for tb in np.arange(tl.t(a), tl.t(b), per):
            put(mus, tb, sy.tama(hz(midi + 12), 0.1)); put(mus, tb + 0.22, sy.tama(hz(midi + 12), 0.055, dur=0.4))
    for a, b in M.get("rise", []):
        t0, t1 = tl.t(a), tl.t(b); sp = max(0.5, t1 - t0)
        gate[int(t0 * SR):int(t1 * SR)] = 1
        m = max(6, int(sp * 6))
        for k in range(m):                      # kora qui monte et s'accélère, shekere qui roule
            u = k / m; tk = t0 + sp * (1 - (1 - u) ** 1.6)
            put(mus, tk, sy.kora(hz(note("mineur", k % 14, 1)), 0.03 + 0.04 * u, dur=1.2))
            put(mus, tk, sy.drum("x", 0.03 + 0.06 * u))
    for a, b in M.get("drone", []):
        gate[int(tl.t(a) * SR):int(tl.t(b) * SR)] = 1
        put(mus, tl.t(a), sy.bass(hz(_root - 24), tl.t(b) - tl.t(a), 0.09, att=2))
    breaths = []
    for a, amp in M.get("hits", []):
        put(sfx, tl.t(a), sy.hit(32, 4.5, float(amp))); put(sfx, tl.t(a), sy.tama(hz(43), 0.4 * float(amp), dur=1.2))
        if float(amp) >= 0.7:                   # la musique se tait juste avant un retournement, puis repart
            breaths.append(tl.t(a))
    put(sfx, tl.vo_end - 0.1, sy.hit(36, 4, 0.8))
    for s0 in stamp_times:
        put(sfx, s0, sy.tama(hz(50), 0.45, dur=0.6, bend=0.6))
    for s0 in shot_starts[1:]:
        put(sfx, s0 - 0.35, sy.whoosh())
    # entrées et sorties de musique en fondu (1,2 s) : jamais de coupure sèche, et rien hors des sections
    k = int(1.2 * SR)
    env = np.convolve(gate, np.ones(k) / k, mode="same")
    for th in breaths:
        a0, a1 = int((th - 0.9) * SR), int((th + 0.15) * SR)
        env[max(0, a0):max(0, a1)] *= 0.0
        k2 = int(0.25 * SR)
        env = np.convolve(env, np.ones(k2) / k2, mode="same") if k2 else env
    mus *= env * np.clip(t / 0.3, 0, 1) * np.clip((D - t) / 1.5, 0, 1)
    return mus, sfx


def build(episode: Path, tl: Timeline, shot_starts: list[float], stamp_times: list[float]) -> Path:
    mus, sfx = compose(tl, shot_starts, stamp_times)
    D = tl.dur

    def norm(x, p): return x / max(1e-9, np.abs(x).max()) * p
    mus = norm(mus, 0.8); sfx = norm(sfx, 0.8)
    work = episode / "build"; work.mkdir(exist_ok=True)
    for name, x in [("music", mus), ("sfx", sfx)]:
        with wave.open(str(work / f"{name}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())
    mix = work / "mix.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(episode / "voice" / "voice.wav"), "-i", str(work / "music.wav"),
                    "-i", str(work / "sfx.wav"), "-filter_complex",
                    f"[0:a]adelay={int(LEAD_IN * 1000)}:all=1,apad,asplit[v1][v2];[1:a]{MUSIC_EQ},volume={MUSIC_LEVEL}[m];"
                    "[m][v1]sidechaincompress=threshold=0.015:ratio=8:attack=40:release=500[md];[2:a]volume=0.5[s];"
                    "[md][s][v2]amix=inputs=3:duration=shortest:weights=1 1 2.2:normalize=0,"
                    "loudnorm=I=-14:TP=-1.5:LRA=11,volume=3dB,alimiter=limit=0.89",
                    "-t", f"{D:.3f}", "-ar", "48000", "-ac", "2", str(mix)], check=True)
    return mix
