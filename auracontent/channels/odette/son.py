"""Musique et bruitages synthétisés en code (rien à créditer) : une musique par monde, puis mixage avec les voix."""
from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np

from .voix_base import SR as SRV
from .voix_base import _read

R = 48000


def T(d):
    return np.arange(int(d * R)) / R


def note(m):
    return 440 * 2 ** ((m - 69) / 12)


def filtre(x, bas=None, haut=None):
    """Passe-bande doux par FFT (équivalent d'un filtre du 2e ordre)."""
    n = 1 << int(np.ceil(np.log2(len(x) + 2048)))
    f = np.fft.rfftfreq(n, 1 / R)
    g = np.ones_like(f)
    if haut:
        g = g / np.sqrt(1 + (f / haut) ** 4)
    if bas:
        r = (f / bas) ** 2
        g = g * r / np.sqrt(1 + r ** 2)
    return np.fft.irfft(np.fft.rfft(x, n) * g, n)[: len(x)]


def env(t, a, d):
    return np.minimum(1, t / a) * np.exp(-t / d)


def cloche(m, d=0.6):
    t = T(d * 3)
    return np.sin(2 * np.pi * note(m) * t + 1.4 * np.exp(-t * 9) * np.sin(2 * np.pi * note(m) * 4 * t)) * env(t, .003, d * .5)


def basse(m, d=0.4):
    t = T(d)
    return filtre(2 * ((note(m) * t) % 1) - 1, None, 520) * env(t, .006, d * .6) * np.minimum(1, (d - t) / .02)


def accordeon(m, d):
    t = T(d)
    x = sum(np.sign(np.sin(2 * np.pi * note(m) * k * t)) * .4 for k in (1, 1.004))
    return filtre(x, 200, 2200) * np.minimum(1, t / .02) * np.minimum(1, (d - t) / .05)


def theremine(m, d, m0=None):
    t = T(d)
    u = np.minimum(1, t / .12)
    p = note(m0 or m) * (note(m) / note(m0 or m)) ** u * (1 + .012 * np.sin(2 * np.pi * 5.8 * t) * np.minimum(1, t / .25))
    return np.sin(2 * np.pi * np.cumsum(p) / R) * np.minimum(1, t / .04) * np.minimum(1, (d - t) / .06)


class Piste:
    """Une piste stéréo où l'on pose des sons ; le hasard est fixé, deux rendus donnent le même film."""

    def __init__(self, duree):
        self.x = np.zeros((int(duree * R), 2))
        self.h = np.random.default_rng(7)

    def pose(self, t, x, g=1.0, p=0.0):
        i = int(t * R)
        if i < 0 or i >= len(self.x):
            return
        x = x[: len(self.x) - i]
        self.x[i:i + len(x), 0] += x * g * (1 - max(0, p))
        self.x[i:i + len(x), 1] += x * g * (1 + min(0, p))

    def bruit(self, d, bas, haut=None):
        return filtre(self.h.normal(0, 1, int(d * R)), bas, haut)

    def guitare(self, m, d=0.7, trem=0.0):
        n = int(R / note(m)); b = self.h.uniform(-1, 1, n); t = T(d); y = np.zeros(len(t)); y[:n] = b[: len(y)]
        for k in range(n, len(y), n):
            b = .5 * (b + np.roll(b, 1)) * .994
            y[k:k + n] = b[: len(y[k:k + n])]
        return y * (1 - trem * .5 * (1 + np.sin(2 * np.pi * 7 * t))) * np.minimum(1, (d - t) / .05)

    def grosse_caisse(self):
        t = T(.22)
        return np.sin(2 * np.pi * (48 * t + 9 * (1 - np.exp(-t * 30)))) * np.exp(-t * 16)

    def caisse(self):
        t = T(.16)
        return self.bruit(.16, 900, 7000) * .5 * np.exp(-t * 24) + .3 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)

    def charley(self):
        return self.bruit(.05, 7000) * .5 * np.exp(-T(.05) * 80)

    def clic(self):
        return self.bruit(.03, 1800, 6000) * np.exp(-T(.03) * 170)


# ---------------------------------------------------------------- musiques : une par monde
def maison(m, a, b, tr=0, tempo=.27, g=1.0):
    acc = [(60, 64, 67, 71), (57, 60, 64, 67), (62, 65, 69, 72), (55, 59, 62, 65)]
    mel = [76, None, 74, 71, None, 72, None, 67, 69, None, 72, None, 71, None, None, None]
    for i, t in enumerate(np.arange(a, b - .05, tempo)):
        c = acc[(i // 8) % 4]
        if i % 8 in (0, 3, 4, 7):
            m.pose(t, basse(c[0] - 24 + tr, .3), .30 * g)
        if i % 8 in (1, 3, 6):
            for n in c:
                m.pose(t, m.guitare(n + tr, .4), .10 * g, -.3)
        if mel[i % 16]:
            m.pose(t, cloche(mel[i % 16] + tr, .5), .13 * g, .25)
        m.pose(t, m.charley(), .10 * g)


def titre(m, a, b):
    mel = [69, None, 72, 76, None, 75, None, 72, 69, None, 67, 64, None, None, 63, 64]
    for i, t in enumerate(np.arange(a, b - .05, .17)):
        m.pose(t, basse([33, 33, 36, 31][(i // 8) % 4], .16), .42)
        if i % 4 == 0:
            m.pose(t, m.grosse_caisse(), .6)
        if i % 8 == 4:
            m.pose(t, m.caisse(), .32)
        m.pose(t, m.charley(), .12)
        if mel[i % 16]:
            m.pose(t, theremine(mel[i % 16] + 12, .32, mel[i % 16] + 10), .17, .2)
            m.pose(t, cloche(mel[i % 16], .3), .12, -.2)


def portail(m, a, b):
    t = T(b - a)
    m.pose(a, (filtre(m.h.normal(0, 1, len(t)), 60, 320) * (.6 + .4 * np.sin(2 * np.pi * 4.5 * t)) + .25 * np.sin(2 * np.pi * 98 * t))
           * np.minimum(1, t / .3) * np.minimum(1, (b - a - t) / .1), .12)
    m.pose(a + .3, theremine(69, max(.5, b - a - .4), 57), .05, .2)


def surf(m, a, b):
    mel = [64, 64, 67, 64, 69, 67, 64, 62]
    for i, t in enumerate(np.arange(a, b - .05, .165)):
        k = (i // 16) % 2 * 5
        if i % 4 == 0:
            m.pose(t, basse(40 + k, .3), .36)
        if i % 8 in (0, 5):
            m.pose(t, m.grosse_caisse(), .5)
        if i % 8 == 4:
            m.pose(t, m.caisse(), .26)
        m.pose(t, m.charley(), .09)
        m.pose(t, m.guitare(mel[i % 8] + k, .35, .6), .26, .3)


def admin(m, a, b):
    mel = [67, 66, 67, None, 63, None, 60, None, None]
    for i, t in enumerate(np.arange(a, b - .05, .34)):
        r = [36, 36, 43, 43][(i // 3) % 4]
        if i % 3 == 0:
            m.pose(t, basse(r, .3), .36)
        else:
            for n in (24, 27, 31):
                m.pose(t, accordeon(r + n, .13), .05, -.2)
        if mel[i % 9]:
            m.pose(t, accordeon(mel[i % 9], .3), .09, .25)
        m.pose(t + .09 * m.h.integers(0, 3), m.clic(), .10, .5)


def gris(m, a, b):
    t = T(b - a)
    x = sum(np.sin(2 * np.pi * note(n) * t + k) + .4 * np.sin(2 * np.pi * note(n) * 1.006 * t) for k, n in enumerate((33, 40, 41)))
    m.pose(a, x * np.minimum(1, t / .3) * np.minimum(1, (b - a - t) / .2), .05)
    for s in np.arange(a + .1, b - .2, .5):
        m.pose(s, cloche(45, .4), .10)


def tictac(m, a, b):
    for i, t in enumerate(np.arange(a + .1, b, .5)):
        m.pose(t, m.clic(), .16 if i % 2 else .22, .4)


def salon(m, a, b):
    """Piano-bar feutré : rendez-vous, hôtel, ascenseur."""
    acc = [(57, 60, 64, 67), (62, 65, 69, 72), (55, 59, 62, 65), (60, 64, 67, 71)]
    for i, t in enumerate(np.arange(a, b - .05, .24)):
        c = acc[(i // 8) % 4]
        if i % 4 == 0:
            m.pose(t, basse(c[(i // 4) % 2 * 2] - 24, .4), .30)
        if i % 8 in (2, 5):
            for n in c:
                m.pose(t, cloche(n, .5), .05, -.25)
        if i % 8 in (0, 3, 6, 7):
            m.pose(t, cloche(c[(i * 3) % 4] + 12, .35), .10, .25)
        m.pose(t, m.charley(), .07 if i % 2 else .11)


def marche(m, a, b):
    """Marche solennelle : tribunal, roi, cérémonie."""
    mel = [60, None, 60, 63, 67, None, 63, None, 65, None, 63, 62, 60, None, None, None]
    for i, t in enumerate(np.arange(a, b - .05, .25)):
        if i % 4 == 0:
            m.pose(t, basse([36, 36, 41, 43][(i // 4) % 4], .45), .38); m.pose(t, m.grosse_caisse(), .5)
        if i % 4 == 2 or i % 16 in (13, 15):
            m.pose(t, m.caisse(), .22)
        if mel[i % 16]:
            for n in (0, 12):
                m.pose(t, accordeon(mel[i % 16] + n, .24), .07, .15)


def arcade(m, a, b):
    """Jeu vidéo : informatique, robots, files d'attente numériques."""
    mel = [72, 76, 79, 84, 79, 76, 74, 77, 81, 77, 74, 71, 72, 72, None, None]
    for i, t in enumerate(np.arange(a, b - .05, .13)):
        s = T(.11)
        if mel[i % 16]:
            m.pose(t, np.sign(np.sin(2 * np.pi * note(mel[i % 16]) * s)) * np.exp(-s * 18), .07, .2)
        if i % 2 == 0:
            m.pose(t, basse([36, 36, 41, 43][(i // 8) % 4] + (12 if i % 4 else 0), .11), .34)
        if i % 8 == 4:
            m.pose(t, m.caisse(), .2)


MUSIQUES = {"salon": salon, "marche": marche, "arcade": arcade, "maison": maison, "maison_bleue": lambda m, a, b: maison(m, a, b, -3, .31, .8), "titre": titre, "portail": portail,
            "surf": surf, "admin": admin, "gris": gris, "tictac": tictac, "silence": lambda m, a, b: None}


# ---------------------------------------------------------------- bruitages : (piste, début, durée du plan)
def _souffle(f, t, d=None, a=250, b=3800):
    n = int(.55 * R); u = np.arange(n) / n; x = f.h.normal(0, 1, n); y = np.zeros(n)
    for k in range(12):
        c = a * (b / a) ** (k / 11)
        y += filtre(x, c * .7, c * 1.4) * np.exp(-((u - k / 11) * 11) ** 2 * .8)
    f.pose(t, y * np.sin(np.pi * u) ** .7, .5)


def _bulles(f, t, d=None):
    s = T(.09)
    for _ in range(9):
        a = f.h.uniform(350, 900)
        f.pose(t + f.h.uniform(0, .8), np.sin(2 * np.pi * (a * s + a * 5 * s * s)) * np.sin(np.pi * s / .09), .10, f.h.uniform(-.6, .6))


def _choc(f, g=1.0):
    t = T(.3)
    return (np.sin(2 * np.pi * (60 * t + 6 * (1 - np.exp(-t * 25)))) * np.exp(-t * 13) + f.bruit(.3, None, 900) * .4 * np.exp(-t * 30)) * g


def _boum(f, t, d=None):
    f.pose(t, _choc(f), .4)


def _arrivee(f, t, d=None):
    _souffle(f, max(0, t - .25)); _bulles(f, max(0, t - .1)); f.pose(t + .38, _choc(f), .3); f.pose(t + .55, _choc(f), .3)


def _plop(f, t, d=None):
    s = T(.14); f.pose(t, np.sin(2 * np.pi * (330 * s + 1900 * s * s)) * np.sin(np.pi * s / .14), .4)


def _nappe(bas, haut, g):
    def jouer(f, t, d):
        s = T(d); f.pose(t, f.bruit(d, bas, haut)[: len(s)] * np.minimum(1, s / .15) * np.minimum(1, (d - s) / .15), g)
    return jouer


def _reveil(f, t, d=None):
    for k in range(17):
        f.pose(t + k * .042, cloche(96 + (k % 2) * 3, .06), .16, .3)
    s = T(.7); f.pose(t, f.bruit(.7, 900, 2600) * np.sign(np.sin(2 * np.pi * 24 * s)) * .5, .12, .3)


def _tapes(f, t, d=None):
    for k in (0, .22, .5, .72):
        f.pose(t + k, filtre(_choc(f), None, 500), .8)


def _agrafe(f, t, d=None):
    f.pose(t, f.clic(), .9); f.pose(t + .05, f.clic(), .7); f.pose(t, _choc(f), .2)


def _gorgee(f, t, d=None):
    s = T(.6); f.pose(t, f.bruit(.6, 1500, 5200) * np.sin(np.pi * s / .6) * (1 + .5 * np.sin(2 * np.pi * 31 * s)), .11)


def _cloches(*ns):
    def jouer(f, t, d=None):
        for k, (n, g) in enumerate(ns):
            f.pose(t + k * .2, cloche(n, .4), g, .3)
    return jouer


def _marteau(f, t, d=None):
    for k in (0, .22, .44):
        s = T(.12); f.pose(t + k, (np.sin(2 * np.pi * 310 * s) + .6 * np.sin(2 * np.pi * 745 * s)) * np.exp(-s * 45) + f.bruit(.12, 300, 4000) * np.exp(-s * 90), .5)


def _sonnerie(f, t, d=None):
    for k in range(6):
        f.pose(t + k * .09, cloche(88 + (k % 2) * 4, .1), .14, -.2)


SONS = {"marteau": _marteau, "sonnerie": _sonnerie, "souffle": _souffle, "bulles": _bulles, "boum": _boum, "arrivee": _arrivee, "plop": _plop, "reveil": _reveil,
        "tapes": _tapes, "agrafe": _agrafe, "gorgee": _gorgee, "vagues": _nappe(200, 1400, .05), "pluie": _nappe(1200, 8000, .045),
        "ding": _cloches((84, .16)), "dingdong": _cloches((79, .22), (74, .22)),
        "grosboum": lambda f, t, d=None: f.pose(t, _choc(f), 1.0), "clic": lambda f, t, d=None: f.pose(t, f.clic(), .6)}


def verifier(plan: dict) -> list[str]:
    err = [f"plan {p['id']} : musique inconnue {p.get('musique')}" for p in plan["plans"] if p.get("musique", "silence") not in MUSIQUES]
    return err + [f"plan {p['id']} : bruitage inconnu {s[0]}" for p in plan["plans"] for s in p.get("sons", []) if s[0] not in SONS]


def _piece(x: np.ndarray) -> np.ndarray:
    return sum(np.pad(x, ((int(R * d), 0), (0, 0)))[: len(x)] * a for d, a in ((.031, .5), (.047, .4), (.071, .3), (.103, .2)))


def mixer(episode: Path) -> Path:
    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    temps = json.loads((episode / "voice" / "temps.json").read_text(encoding="utf-8"))
    musique, sons, voix = (Piste(temps["duree"]) for _ in range(3))
    suites: list[list] = []                       # plans qui se suivent avec la même musique : un seul morceau
    for p, q in zip(plan["plans"], temps["plans"]):
        nom = p.get("musique", "silence")
        if suites and suites[-1][0] == nom:
            suites[-1][2] = q["t1"]
        else:
            suites.append([nom, q["t0"], q["t1"]])
        for s, a, *_ in p.get("sons", []):
            SONS[s](sons, q["t0"] + a, q["t1"] - q["t0"] - a)
    for nom, a, b in suites:
        MUSIQUES[nom](musique, a, b)
    baisse = np.ones(len(voix.x))
    effets = {ln["id"]: ln.get("effet") for ln in plan["lignes"]}
    cote = {"ODETTE": .12, "BASILE": -.15}
    for ln in temps["lignes"]:
        x = _read(episode / "voice" / "lignes" / f"{ln['id']}.wav")
        x = np.interp(np.arange(len(x) * R // SRV) * SRV / R, np.arange(len(x)), x)
        if effets[ln["id"]] == "hublot":
            x = filtre(x, 250, 1700) * 1.6
        voix.pose(ln["t0"], x, 1, cote.get(ln["qui"], .2))
        i = int(ln["t0"] * R)
        baisse[max(0, i - 3000): i + len(x) + 4000] = .42
    lisse = np.convolve(np.pad(baisse[::48], 50, mode="edge"), np.ones(100) / 100, "same")[50:-50]
    baisse = np.interp(np.arange(len(baisse)), np.arange(len(lisse)) * 48, lisse)
    x = (musique.x + .35 * _piece(musique.x)) * baisse[:, None] * .62 + (sons.x + .2 * _piece(sons.x)) * .8 + voix.x
    x = np.tanh(x * 1.1) * .9
    n = int(.25 * R); x[-n:] *= np.linspace(1, 0, n)[:, None]
    sortie = episode / "build" / "mix.wav"
    sortie.parent.mkdir(exist_ok=True)
    with wave.open(str(sortie), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(R)
        w.writeframes((np.clip(x, -1, 1) * 32000).astype(np.int16).tobytes())
    return sortie
