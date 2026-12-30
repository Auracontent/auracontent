"""Musique composée, bruitages et mixage d'un short d'archives d'« Avant les Frontières ».

13/12/2026 : la palette d'instruments suit la région de l'épisode (palettes.py : Sahel, Golfe de Guinée, Éthiopie,
Afrique australe, Madagascar, Afrique du Nord, Afrique centrale, côte swahilie) ; musique en stéréo avec une acoustique
de salle (reverb). La description ci-dessous est celle de la palette « sahel » (par défaut).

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
MUSIC_LEVEL_DOC = 0.20 # épisodes longs, style documentaire : encore plus discrète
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


def _lisse(x: np.ndarray, k: int) -> np.ndarray:
    """Moyenne glissante sur k échantillons, comme np.convolve(x, ones(k)/k, "same") mais en temps linéaire (un épisode de
    15 min demandait 5 min de calcul)."""
    if len(x) < k:
        return np.convolve(x, np.ones(k) / k, mode="same")
    c = np.cumsum(np.concatenate([np.zeros(k - (k - 1) // 2), x, np.zeros((k - 1) // 2)]))
    return np.clip((c[k:] - c[:-k]) / k, 0, None)


def _pan(x: np.ndarray, pan: float) -> np.ndarray:
    """Mono -> stéréo à puissance constante ; pan de -1 (gauche) à 1 (droite)."""
    a = (pan + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], axis=1)


def compose(tl: Timeline, shot_starts: list[float], stamp_times: list[float],
            swooshes: list[float] | None = None, library=None) -> tuple[np.ndarray, np.ndarray]:
    """(musique stéréo [n, 2], bruitages mono) à 44,1 kHz sur toute la durée de la vidéo.

    La palette d'instruments est celle de la région de l'épisode (palettes.py : `music.region`, ou devinée d'après le
    texte) ; la tonalité et les figures changent d'un épisode à l'autre (episode_key). `swooshes` : instants des
    transitions marquées (noir, flash) qui reçoivent un souffle ; None = à chaque changement de plan (Shorts)."""
    from . import palettes
    global _root
    _root, shift = episode_key(tl.plan)
    from . import sons
    pal = palettes.get(palettes.infer_region(tl.plan))
    ins = palettes.Instruments()
    lib = library if library is not None else sons.Library()
    sy = Synth()
    D = tl.dur; n = int(SR * D); t = np.arange(n) / SR
    mus, sfx, gate = np.zeros((n, 2)), np.zeros(n), np.zeros(n)

    def put(buf, t0, x, pan=None):
        i = int(t0 * SR); a = max(0, -i); j = min(n, i + len(x))
        if j <= max(0, i):
            return
        seg = x[a:a + j - max(0, i)]
        if buf.ndim == 2:
            seg = _pan(seg, 0.0 if pan is None else pan)
        buf[max(0, i):j] += seg

    def deg(scale, d, octave=0):
        o, k = divmod(d, len(scale))
        return _root + 12 * (octave + o) + scale[k]

    def drum(ch, amp):
        meth, kw, *slot = pal.drums[ch]
        real = lib.hit(slot[0], amp * 2.2) if slot else None      # vrai son enregistré (sons.py) s'il existe
        return real if real is not None else getattr(ins, meth)(amp=amp, **kw)

    def voice(name):
        """Instrument accordé : vraie note enregistrée accordée à la fréquence voulue, sinon synthèse."""
        synth = getattr(ins, name); slot = palettes.REAL.get(name)

        def play(f, amp, **kw):
            real = lib.note(slot, f, amp * 2.0) if slot and lib.has(slot) else None
            return real if real is not None else synth(f, amp, **kw)
        return play

    lead, accomp, accent = voice(pal.lead), voice(pal.accomp), getattr(ins, pal.accent)
    M = tl.plan.get("music", {})
    lo, hi = pal.pans["lead"]
    for si, sec in enumerate(M.get("sections", [["0", "fin", "mineur", 4.0, 1]])):
        fig = pal.leads[(si + shift) % len(pal.leads)]
        a, b, mode, step = sec[:4]
        level = int(sec[4]) if len(sec) > 4 else 1
        mode = ALIAS.get(mode, mode if mode in pal.scales else "mineur")
        scale = pal.scales[mode]
        t0, t1 = tl.t(a), tl.t(b)
        gate[int(t0 * SR):int(min(D, t1) * SR)] = 1
        bar = float(step) / 2; tick = bar / pal.ticks; k = 0; tt = t0
        while tt < t1 - 0.2:
            cyc = k % 2
            first = next((d for d in fig[cyc] if d is not None), 0)
            put(mus, tt, ins.bass(hz(deg(scale, first, -1)), bar + 0.6, 0.05, att=0.4), pal.pans["bass"])
            for j in range(pal.ticks):
                tj = tt + j * tick
                if tj >= t1 - 0.15:
                    break
                d = fig[cyc][j % len(fig[cyc])]
                if d is not None:                       # pouce grave à gauche, index aigu à droite
                    up = 1 if j % 3 else 0
                    put(mus, tj, lead(hz(deg(scale, d, pal.octave + up)), 0.05 if up else 0.065),
                        hi if up else lo)
                for lv, pat in sorted(pal.perc.items()):
                    if level >= lv and j < len(pat) and pat[j] != ".":
                        amp = {0: 0.04, 1: 0.05, 2: 0.09}.get(lv, 0.06) + 0.015 * (j % 3 == 0)
                        put(mus, tj, drum(pat[j], amp), (-0.25, 0.3, 0.0)[lv % 3])
                if level >= 3:
                    ad = pal.accomps[cyc][j % len(pal.accomps[cyc])]
                    if ad is not None:
                        put(mus, tj, accomp(hz(deg(scale, ad, 1)), 0.045), pal.pans["accomp"])
            if level >= 3 and cyc == 1:
                hit_t = tt + int(pal.ticks * 0.75) * tick
                real = lib.hit(palettes.REAL[pal.accent], 0.16)
                if real is not None:
                    put(mus, hit_t, real, 0.1)
                elif pal.accent == "talking":
                    put(mus, hit_t, ins.talking(hz(55), 0.07, bend=0.5), 0.1)
                elif pal.accent == "frame_snare":
                    put(mus, hit_t, ins.frame_snare(0.08), 0.1)
                else:
                    put(mus, hit_t, ins.skin(60, 0.09, 0.6, 0.3, 7), 0.1)
            tt += bar; k += 1
    scale0 = pal.scales["mineur"]
    for a, b, per, midi in M.get("pulse", []):
        gate[int(tl.t(a) * SR):int(tl.t(b) * SR)] = 1
        for tb in np.arange(tl.t(a), tl.t(b), per):
            put(mus, tb, ins.talking(hz(midi + 12), 0.1), 0.0); put(mus, tb + 0.22, ins.talking(hz(midi + 12), 0.055, dur=0.4), 0.0)
    for a, b in M.get("rise", []):
        t0, t1 = tl.t(a), tl.t(b); sp = max(0.5, t1 - t0)
        gate[int(t0 * SR):int(t1 * SR)] = 1
        m = max(6, int(sp * 6))
        for k in range(m):                      # la figure monte et s'accélère, les hochets roulent
            u = k / m; tk = t0 + sp * (1 - (1 - u) ** 1.6)
            put(mus, tk, lead(hz(deg(scale0, k % (2 * len(scale0)), 1)), 0.03 + 0.04 * u), lo + (hi - lo) * u)
            put(mus, tk, ins.shaker(0.03 + 0.06 * u), -0.2)
    for a, b in M.get("drone", []):
        gate[int(tl.t(a) * SR):int(tl.t(b) * SR)] = 1
        put(mus, tl.t(a), ins.bass(hz(_root - 24), tl.t(b) - tl.t(a), 0.09, att=2), 0.0)
    breaths = []
    for a, amp in M.get("hits", []):
        put(sfx, tl.t(a), sy.hit(32, 4.5, float(amp))); put(sfx, tl.t(a), sy.tama(hz(43), 0.4 * float(amp), dur=1.2))
        if float(amp) >= 0.7:                   # la musique se tait juste avant un retournement, puis repart
            breaths.append(tl.t(a))
    if not tl.plan.get("net"):                 # Short coupé net : pas d'impact dont la résonance serait tranchée
        put(sfx, tl.vo_end - 0.1, sy.hit(36, 4, 0.8))
    for b in tl.plan.get("bruitages", []):           # vrais bruitages (sons.py) : feu, foule, chevaux, canon…
        t0 = tl.t(b.get("de", b.get("at", 0))); t1 = tl.t(b.get("a", b.get("to", t0 + 6)))
        amb = lib.ambience(b["son"], max(0.5, t1 - t0), float(b.get("niveau", 0.25)))
        if amb is not None:
            put(sfx, t0, amb)
    compose.used = lib
    for s0 in stamp_times:
        put(sfx, s0, sy.tama(hz(50), 0.45, dur=0.6, bend=0.6))
    for s0 in (shot_starts[1:] if swooshes is None else swooshes):
        put(sfx, s0 - 0.35, sy.whoosh())
    if tl.plan.get("style") == "documentaire":       # les vraies voix d'archives s'écoutent seules
        for a, b, *_ in tl.paroles:
            gate[max(0, int((a - 1.0) * SR)):int((b + 0.8) * SR)] = 0
    # entrées et sorties de musique en fondu (1,2 s) : jamais de coupure sèche, et rien hors des sections
    k = int(1.2 * SR)
    env = _lisse(gate, k)
    for th in breaths:
        a0, a1 = int((th - 0.9) * SR), int((th + 0.15) * SR)
        env[max(0, a0):max(0, a1)] *= 0.0
        k2 = int(0.25 * SR)
        env = _lisse(env, k2)
    env = env * np.clip(t / 0.3, 0, 1) * np.clip((D - t) / 1.5, 0, 1)
    mus *= env[:, None]
    return reverb(mus), sfx


def reverb(x: np.ndarray, rt60: float = 1.7, wet: float = 0.22, predelay: float = 0.018, seed: int = 9) -> np.ndarray:
    """Acoustique d'une salle (bruit décorrélé à décroissance exponentielle, différent à gauche et à droite) : la
    musique ne sonne plus « sortie d'un ordinateur ». Convolution par blocs (FFT)."""
    rng = np.random.default_rng(seed)
    m = int(rt60 * SR); tt = np.arange(m) / SR
    decay = np.exp(-6.91 * tt / rt60)
    ir = rng.normal(0, 1, (m, 2)) * decay[:, None]
    for c in range(2):                                  # plus sombre en fin de queue (l'air absorbe les aigus)
        ir[:, c] = np.convolve(ir[:, c], np.ones(6) / 6, mode="same")
    ir = np.concatenate([np.zeros((int(predelay * SR), 2)), ir])
    ir /= np.sqrt((ir ** 2).sum(axis=0, keepdims=True)) + 1e-12
    n, L = len(x), len(ir)
    B = 1 << 16; F = 1 << int(np.ceil(np.log2(B + L - 1)))
    out = np.zeros((n + L, 2))
    H = np.fft.rfft(ir, F, axis=0)
    for i in range(0, n, B):
        blk = x[i:i + B]
        y = np.fft.irfft(np.fft.rfft(blk, F, axis=0) * H, F, axis=0)[: len(blk) + L - 1]
        out[i:i + len(y)] += y
    return x + wet * out[:n]


def build_documentaire(episode: Path, tl: Timeline) -> Path:
    """Mixage du style documentaire : la voix d'abord, la musique de la région glissée dessous, -16 LUFS, pas de bruitage."""
    import json
    work = episode / "build"; work.mkdir(exist_ok=True)
    mix = work / "mix.wav"
    voice = ["-i", str(episode / "voice" / "voice.wav")]
    end = ["-t", f"{tl.dur:.3f}", "-ar", "48000", "-ac", "2", str(mix)]
    delay, loud = f"adelay={int(LEAD_IN * 1000)}:all=1,apad", "loudnorm=I=-16:TP=-1.5:LRA=11"
    sons = {"credits": [], "sons": []}
    if not (tl.plan.get("music") or {}).get("sections"):       # "music": false
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *voice, "-af", f"{delay},{loud}", *end], check=True)
    else:
        mus, _ = compose(tl, [], [], [])
        lib = compose.used
        sons = {"credits": lib.credits(), "sons": sorted(lib.used)}
        mus = mus / max(1e-9, np.abs(mus).max()) * 0.8
        with wave.open(str(work / "music.wav"), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((mus * 32767).astype(np.int16).tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *voice, "-i", str(work / "music.wav"), "-filter_complex",
                        f"[0:a]{delay},asplit[v1][v2];[1:a]{MUSIC_EQ},volume={MUSIC_LEVEL_DOC}[m];"
                        "[m][v1]sidechaincompress=threshold=0.015:ratio=8:attack=60:release=900[md];"
                        f"[md][v2]amix=inputs=2:duration=shortest:weights=1 2.2:normalize=0,{loud}", *end], check=True)
    (work / "sons.json").write_text(json.dumps(sons, ensure_ascii=False))
    return mix


def build(episode: Path, tl: Timeline, shot_starts: list[float], stamp_times: list[float],
          swooshes: list[float] | None = None) -> Path:
    import json
    if tl.plan.get("style") == "documentaire":     # la voix, les vraies voix, la musique de la région ; aucun bruitage
        return build_documentaire(episode, tl)
    mus, sfx = compose(tl, shot_starts, stamp_times, swooshes)
    lib = getattr(compose, "used", None)
    (episode / "build").mkdir(exist_ok=True)
    (episode / "build" / "sons.json").write_text(json.dumps(          # crédits des vrais sons (description.py)
        {"credits": lib.credits() if lib else [], "sons": sorted(lib.used) if lib else []}, ensure_ascii=False))
    D = tl.dur

    def norm(x, p): return x / max(1e-9, np.abs(x).max()) * p
    mus = norm(mus, 0.8); sfx = norm(sfx, 0.8)
    work = episode / "build"; work.mkdir(exist_ok=True)
    for name, x in [("music", mus), ("sfx", sfx)]:
        with wave.open(str(work / f"{name}.wav"), "wb") as w:
            w.setnchannels(2 if x.ndim == 2 else 1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((x * 32767).astype(np.int16).tobytes())
    mix = work / "mix.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(episode / "voice" / "voice.wav"), "-i", str(work / "music.wav"),
                    "-i", str(work / "sfx.wav"), "-filter_complex",
                    f"[0:a]adelay={int(LEAD_IN * 1000)}:all=1,apad,asplit[v1][v2];[1:a]{MUSIC_EQ},volume={MUSIC_LEVEL}[m];"
                    "[m][v1]sidechaincompress=threshold=0.015:ratio=8:attack=40:release=500[md];[2:a]volume=0.5[s];"
                    "[md][s][v2]amix=inputs=3:duration=shortest:weights=1 1 2.2:normalize=0,"
                    "loudnorm=I=-14:TP=-1.5:LRA=11,volume=3dB,alimiter=limit=0.89" + (f",afade=t=out:st={D - 0.2:.3f}:d=0.2" if tl.plan.get("net") else ""),
                    "-t", f"{D:.3f}", "-ar", "48000", "-ac", "2", str(mix)], check=True)
    return mix
