"""Palettes musicales par région : chaque épisode sonne comme la région dont il parle.

Tout est synthétisé ici (aucun enregistrement, aucun droit d'auteur) ; ce sont des couleurs INSPIRÉES des musiques de
ces régions, pas des imitations de morceaux. Une palette donne :
  - les instruments : `lead` (la figure qui tourne), `accomp` (la 2e voix), `bass`, `accent` (coups, transitions),
    et les percussions (`perc` : un caractère -> un son) ;
  - la mesure (`ticks` par mesure : 12 pour un 12/8 ou un 6/8 doublé, 16 pour un 4/4 en doubles croches) ;
  - les gammes des trois modes du plan (« mineur », « majeur », « sauta ») ;
  - des figures (degrés de la gamme) et des rythmes, qui s'empilent selon l'intensité de la section (0 à 3).

Région : `"music": {"region": "sahel"}` dans plan.json ; sinon devinée d'après le titre et le texte (REGION_WORDS).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

import numpy as np

SR = 44100


# ---------- instruments ----------
class Instruments:
    """Synthèse vectorisée (numpy), sans boucle par échantillon. Chaque son est mono ; le panoramique est donné à
    part par la palette."""

    def __init__(self, seed: int = 5):
        self.rng = np.random.default_rng(seed)

    def _t(self, dur):
        return np.arange(int(dur * SR)) / SR

    def lp(self, x, k):
        c = np.cumsum(np.concatenate([[0], x])); y = (c[k:] - c[:-k]) / k
        return np.concatenate([y, np.zeros(len(x) - len(y))])

    def noise(self, n):
        return self.rng.normal(0, 1, n)

    @staticmethod
    def _attack(t, ms):
        return np.minimum(1, t / (ms / 1000))           # attaque d'au moins quelques ms : jamais de clic

    def pluck(self, f, amp, dur=2.2, bright=1.0, decay=1.4, inharm=0.0004, body=0.12, n=8):
        """Corde pincée générique (kora, ngoni, krar, valiha, oud) : harmoniques qui s'éteignent d'autant plus vite
        qu'elles sont aiguës, attaque de l'ongle ou du plectre."""
        t = self._t(dur)
        s = sum(h ** (-1.9 + 0.3 * bright) * np.sin(2 * np.pi * f * h * (1 + inharm * h * h) * t + h)
                * np.exp(-t * (decay + 2.2 * h / bright)) for h in range(1, n))
        attack = self.lp(self.noise(len(t)), 12) * np.exp(-t * 120) * body
        return amp * (s + attack) * self._attack(t, 3)

    def kora(self, f, amp):
        return self.pluck(f, amp)

    def ngoni(self, f, amp):                              # luth du Sahel : plus sec, plus nasal que la kora
        return self.pluck(f, amp, dur=1.4, bright=1.4, decay=2.6, body=0.2)

    def krar(self, f, amp):                               # lyre éthiopienne : cordes claires qui résonnent
        return self.pluck(f, amp, dur=2.6, bright=1.6, decay=1.0, inharm=0.0008, body=0.08)

    def valiha(self, f, amp):                             # cithare en bambou de Madagascar : brillante, cristalline
        return self.pluck(f, amp, dur=2.0, bright=2.0, decay=1.6, inharm=0.0012, body=0.06)

    def oud(self, f, amp):                                # luth sans frettes : grave, rond, petite glissade d'attaque
        t = self._t(1.6)
        ff = f * (1 + 0.012 * np.exp(-t * 30))
        ph = 2 * np.pi * np.cumsum(ff) / SR
        s = sum(h ** -1.5 * np.sin(h * ph + h) * np.exp(-t * (2.0 + 3.0 * h)) for h in range(1, 7))
        return amp * (s + self.lp(self.noise(len(t)), 8) * np.exp(-t * 90) * 0.15) * self._attack(t, 2)

    def bowed(self, f, amp, dur=1.2):                     # masenqo (vièle à une corde) : archet, vibrato lent
        t = self._t(dur)
        vib = 1 + 0.006 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1, t / 0.3)
        ph = 2 * np.pi * np.cumsum(f * vib) / SR
        s = sum((0.9 ** h) / h * np.sin(h * ph) for h in range(1, 10))
        env = np.minimum(1, t / 0.12) * np.minimum(1, np.maximum(0, dur - t) / 0.25)
        return amp * 0.6 * s * env

    def mallet(self, f, amp, ratios=(1, 3.93, 9.2), decays=(7, 22, 45), buzz=0.35, dur=1.0):
        """Lame frappée (balafon, marimba) : partiels inharmoniques ; `buzz` = mirliton de la calebasse."""
        t = self._t(dur)
        s = sum(g * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d) for r, d, g in zip(ratios, decays, (1, 0.35, 0.12)))
        if buzz:
            s = s * (1 + buzz * np.sign(np.sin(2 * np.pi * f * 0.5 * t)) * np.exp(-t * 12))
        return amp * s * self._attack(t, 1.5)

    def balafon(self, f, amp):
        return self.mallet(f, amp)

    def marimba(self, f, amp):                            # marimba / timbila : bois chaud, sans mirliton
        return self.mallet(f, amp, ratios=(1, 4.0, 9.9), decays=(5, 18, 40), buzz=0.0, dur=1.3)

    def mbira(self, f, amp):                              # lamellophone (mbira, likembe) : lames de métal + grésillement
        t = self._t(1.8)
        s = (np.sin(2 * np.pi * f * t) * np.exp(-t * 2.2) + 0.3 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 14)
             + 0.1 * np.sin(2 * np.pi * f * 11.8 * t) * np.exp(-t * 30))
        rattle = 0.15 * (self.lp(self.noise(len(t)), 2) - self.lp(self.noise(len(t)), 6)) * np.exp(-t * 6) * np.abs(s)
        return amp * (s + rattle) * self._attack(t, 1.5)

    def bell(self, f, amp, dur=0.9):                      # gankogui (double cloche en fer) : partiels métalliques
        t = self._t(dur)
        s = sum(g * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d)
                for r, d, g in ((1, 6, 1), (2.76, 9, 0.5), (5.4, 16, 0.25), (8.93, 25, 0.12)))
        return amp * s * self._attack(t, 0.8)

    def skin(self, f, amp, dur=0.45, drop=0.35, decay=11, snap=0.0):
        """Peau frappée (djembé basse, sato, kebero, bendir, ngoma) : note qui descend + bruit de frappe."""
        t = self._t(dur)
        ff = f * (1 - drop * np.minimum(1, t / 0.12))
        s = np.sin(2 * np.pi * np.cumsum(ff) / SR) * np.exp(-t * decay)
        if snap:
            n = self.noise(len(t)); s = s + snap * (self.lp(n, 3) - self.lp(n, 14)) * np.exp(-t * 50)
        return amp * s * self._attack(t, 0.6)

    def slap(self, amp, bright=1.0, dur=0.3):             # claqué sec (djembé, darbuka « tek »)
        t = self._t(dur); n = self.noise(len(t))
        k = max(2, int(3 / bright))
        return amp * 0.35 * (self.lp(n, k) - self.lp(n, 14)) * np.exp(-t * 60) * self._attack(t, 0.4)

    def shaker(self, amp, dur=0.2, grain=2):              # shekere, kayamba, hochet : perles, graines
        t = self._t(dur); n = self.noise(len(t))
        return amp * 0.2 * (self.lp(n, grain) - self.lp(n, 8)) * np.exp(-t * 38) * self._attack(t, 2)

    def frame_snare(self, amp):                           # bendir : peau grave + timbre (cordes sous la peau)
        t = self._t(0.5); n = self.noise(len(t))
        return self.skin(95, amp, 0.5, 0.2, 9) + amp * 0.2 * (self.lp(n, 2) - self.lp(n, 9)) * np.exp(-t * 14)

    def logdrum(self, f, amp):                            # tambour à fente (bois creusé) : ton boisé, court
        return self.mallet(f, amp, ratios=(1, 2.7), decays=(16, 40), buzz=0.0, dur=0.5)

    def talking(self, f, amp, dur=0.7, bend=0.35):        # tama / dondo : tambour parlant, la note glisse
        t = self._t(dur)
        ff = f * (1 + bend * np.exp(-t * 9))
        return amp * (np.sin(2 * np.pi * np.cumsum(ff) / SR) * np.exp(-t * 6)
                      + 0.2 * self.lp(self.noise(len(t)), 8) * np.exp(-t * 60)) * self._attack(t, 0.6)

    def bass(self, f, dur, amp, att=1.5):
        t = self._t(max(0.1, dur))
        s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t + 1) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
        return amp * s * np.minimum(1, t / att) * np.minimum(1, np.maximum(0, dur - t) / att)


# ---------- palettes ----------
@dataclass
class Palette:
    name: str
    label: str
    lead: str                     # méthode de Instruments
    accomp: str
    accent: str                   # coups sur les tampons, montées, fin de cycle à l'intensité 3
    ticks: int                    # subdivisions par mesure
    scales: dict                  # mode du plan -> intervalles (demi-tons)
    leads: list                   # figures : [[mesure 1], [mesure 2]] en degrés (None = silence)
    accomps: list                 # figure de la 2e voix (intensité 3)
    perc: dict                    # intensité -> motif (une lettre par subdivision, "." = rien)
    drums: dict                   # lettre -> (méthode, paramètres)
    pans: dict = field(default_factory=lambda: {"lead": (-0.35, 0.35), "accomp": 0.45, "bass": 0.0})
    octave: int = 1               # octave de la figure principale au-dessus de la tonique


S12 = "x.xx.xx.xx.x"
# lettre -> (son calculé, paramètres, emplacement du vrai son dans sons.py) : le vrai son est joué s'il existe
WEST = {"B": ("skin", dict(f=85, drop=0.35, decay=11), "djembe_basse"),
        "T": ("skin", dict(f=300, drop=0.05, decay=24, snap=0.12), "djembe_ton"),
        "S": ("slap", dict(bright=1.0), "djembe_claque"), "x": ("shaker", dict(), "shekere"),
        "k": ("bell", dict(f=880, dur=0.5), "cloche")}
# instrument calculé -> vrai son (sons.py) ; absent = toujours calculé (vièle, tambour à fente)
REAL = {"kora": "kora", "ngoni": "ngoni", "krar": "krar", "valiha": "valiha", "oud": "oud", "mbira": "mbira",
        "balafon": "balafon", "marimba": "marimba", "talking": "tambour_parlant", "frame_snare": "bendir",
        "skin": "doundoun"}

PALETTES = {
    "sahel": Palette(
        "sahel", "Sahel mandingue (Mali, Songhaï, Ghana ancien) : kora, ngoni, djembé, balafon",
        lead="kora", accomp="balafon", accent="talking", ticks=12,
        scales={"mineur": [0, 2, 3, 5, 7, 9, 10], "majeur": [0, 2, 4, 5, 7, 9, 11], "sauta": [0, 2, 4, 6, 7, 9, 11]},
        leads=[[[0, 4, 2, 7, 4, 9, 0, 4, 2, 7, 11, 9], [-2, 3, 1, 6, 3, 8, -2, 3, 5, 6, 3, 8]],
               [[0, 2, 4, 2, 7, 4, 0, 2, 4, 9, 7, 4], [-3, 1, 2, 1, 6, 2, -3, 1, 2, 8, 6, 2]],
               [[0, 7, 4, 9, 7, 11, 2, 7, 4, 9, 7, 4], [-1, 6, 3, 8, 6, 10, 1, 6, 3, 8, 6, 3]]],
        accomps=[[7, None, 9, 7, None, 4, 7, None, 9, 11, 9, 7], [6, None, 8, 6, None, 3, 5, None, 6, 8, 6, 5]],
        perc={1: S12, 2: "B..T.TS.TT.S"}, drums=WEST),
    "golfe": Palette(
        "golfe", "Golfe de Guinée (Dahomey, Yoruba, Ashanti) : cloche gankogui, tambours sato, hochets, appels",
        lead="ngoni", accomp="marimba", accent="talking", ticks=12,
        scales={"mineur": [0, 3, 5, 7, 10], "majeur": [0, 2, 4, 7, 9], "sauta": [0, 2, 5, 7, 9]},
        leads=[[[0, None, 2, 1, None, 3, 2, None, 4, 3, 2, 1], [0, None, 1, 2, None, 4, 3, None, 2, 1, None, 0]],
               [[4, 3, None, 2, 3, None, 1, 2, None, 0, 1, None], [5, 4, None, 3, 2, None, 3, 1, None, 0, None, -1]]],
        accomps=[[0, None, None, 2, None, None, 4, None, None, 2, None, None],
                 [-1, None, None, 1, None, None, 3, None, None, 1, None, None]],
        perc={0: "k.k.kk.k.k.k", 1: "k.kxkkxk.kxk", 2: "B..T.SB.T.TS"},     # la cloche tient le cycle (6/8 standard)
        drums={**WEST, "B": ("skin", dict(f=70, drop=0.3, decay=8), "doundoun"), "k": ("bell", dict(f=990, dur=0.6), "cloche")},
        pans={"lead": (-0.25, 0.25), "accomp": -0.4, "bass": 0.0}),
    "ethiopie": Palette(
        "ethiopie", "Corne de l'Afrique (Éthiopie, Aksoum) : krar, masenqo, kebero, gammes qenet",
        lead="krar", accomp="bowed", accent="skin", ticks=12,
        scales={"mineur": [0, 1, 5, 7, 8], "majeur": [0, 2, 4, 7, 9], "sauta": [0, 2, 3, 7, 8]},  # ambassel, tezeta, anchihoye
        leads=[[[0, 2, 1, 3, 2, 4, 3, 2, 1, 2, 0, None], [1, 3, 2, 4, 3, 5, 4, 3, 2, 1, 0, None]],
               [[4, None, 3, 2, None, 1, 2, None, 3, 4, None, 2], [3, None, 2, 1, None, 0, 1, None, 2, 0, None, -1]]],
        accomps=[[4, None, None, None, None, None, 3, None, None, None, None, None],
                 [2, None, None, None, None, None, 1, None, None, None, None, None]],
        perc={1: "x..x.xx..x.x", 2: "B.TB.TB.T.TT"},                       # 6/8 « chik-chika »
        drums={**WEST, "B": ("skin", dict(f=75, drop=0.25, decay=9), "doundoun"),
               "T": ("skin", dict(f=220, drop=0.1, decay=20, snap=0.08), "djembe_ton"), "x": ("shaker", dict(), "hochet")},
        pans={"lead": (-0.3, 0.3), "accomp": 0.5, "bass": 0.0}),
    "australe": Palette(
        "australe", "Afrique australe (Grand Zimbabwe, Mutapa, Zoulous) : mbira en figures imbriquées, marimba, hosho",
        lead="mbira", accomp="marimba", accent="skin", ticks=12,
        scales={"mineur": [0, 2, 3, 5, 7, 8, 10], "majeur": [0, 2, 4, 5, 7, 9, 10], "sauta": [0, 2, 4, 5, 7, 9, 11]},
        leads=[[[0, 4, 2, 4, 0, 5, 2, 5, 1, 4, 2, 4], [0, 4, 2, 4, -1, 3, 1, 3, -2, 2, 0, 2]],
               [[2, 6, 4, 6, 1, 5, 3, 5, 0, 4, 2, 4], [2, 6, 4, 6, 0, 4, 2, 4, -1, 3, 1, 3]]],
        accomps=[[0, None, 4, None, 2, None, 0, None, 5, None, 2, None], [-1, None, 3, None, 1, None, -1, None, 4, None, 1, None]],
        perc={1: "x.xx.xx.xx.x", 2: "B..x.xB.xx.x"},                       # hosho (hochets) en 12/8
        drums={**WEST, "x": ("shaker", dict(grain=3), "hochet"), "B": ("skin", dict(f=65, drop=0.3, decay=7), "doundoun")},
        pans={"lead": (-0.4, 0.4), "accomp": 0.3, "bass": 0.0}, octave=1),
    "madagascar": Palette(
        "madagascar", "Madagascar (Merina, Sakalava) : valiha, kabosy, hochets kaiamba, rythme ternaire",
        lead="valiha", accomp="ngoni", accent="skin", ticks=12,
        scales={"mineur": [0, 2, 3, 5, 7, 8, 10], "majeur": [0, 2, 4, 5, 7, 9, 11], "sauta": [0, 2, 4, 5, 7, 9, 10]},
        leads=[[[0, 2, 4, 7, 4, 2, 1, 3, 5, 7, 5, 3], [2, 4, 6, 9, 6, 4, 0, 2, 4, 7, 4, 2]],
               [[7, 5, 4, 2, 4, 5, 6, 4, 3, 1, 3, 4], [5, 4, 2, 0, 2, 4, 4, 2, 0, -1, 0, 2]]],
        accomps=[[0, None, 2, 0, None, 2, 1, None, 3, 1, None, 3], [2, None, 4, 2, None, 4, 0, None, 2, 0, None, 2]],
        perc={1: "xxxxxxxxxxxx", 2: "B.xT.xB.xT.x"},
        drums={**WEST, "x": ("shaker", dict(grain=2), "hochet")},
        pans={"lead": (-0.3, 0.3), "accomp": -0.45, "bass": 0.0}),
    "nord": Palette(
        "nord", "Afrique du Nord (Carthage, Maghreb, Égypte, Nubie) : oud, bendir, darbuka, gamme hijaz",
        lead="oud", accomp="bowed", accent="frame_snare", ticks=16,
        scales={"mineur": [0, 1, 4, 5, 7, 8, 10], "majeur": [0, 2, 3, 5, 7, 8, 10], "sauta": [0, 2, 3, 6, 7, 9, 10]},
        leads=[[[0, None, 1, 2, 1, None, 0, None, 2, 3, 4, 3, 2, None, 1, None], [4, None, 3, 2, 3, None, 2, 1, 0, None, 1, 2, 1, None, 0, None]],
               [[4, 5, 4, 3, 2, None, 3, 2, 1, None, 2, 1, 0, None, None, None], [2, 3, 2, 1, 0, None, 1, 0, -1, None, 0, 1, 0, None, None, None]]],
        accomps=[[0] + [None] * 7 + [4] + [None] * 7, [3] + [None] * 7 + [0] + [None] * 7],
        perc={1: "F...F...F...F...", 2: "D..T..T.D...T..."},                # maqsum : doum, tek
        drums={"F": ("frame_snare", dict(), "bendir"), "D": ("skin", dict(f=90, drop=0.3, decay=10), "darbuka_doum"),
               "T": ("slap", dict(bright=1.5), "darbuka_tek"), "x": ("shaker", dict(), "hochet")},
        pans={"lead": (-0.2, 0.2), "accomp": 0.45, "bass": 0.0}, octave=0),
    "centre": Palette(
        "centre", "Afrique centrale (Kongo, Kuba, Luba, Lunda) : likembe, tambours à fente, polyrythmie",
        lead="mbira", accomp="logdrum", accent="talking", ticks=12,
        scales={"mineur": [0, 3, 5, 7, 10], "majeur": [0, 2, 4, 7, 9], "sauta": [0, 2, 4, 6, 9]},
        leads=[[[0, 2, None, 1, 3, None, 2, 4, None, 1, 3, None], [0, 2, None, 1, 3, None, -1, 1, None, 0, 2, None]],
               [[4, 3, 2, None, 3, 2, 1, None, 2, 1, 0, None], [3, 2, 1, None, 2, 1, 0, None, 1, 0, -1, None]]],
        accomps=[[0, None, None, 2, None, 0, None, None, 2, None, 1, None], [1, None, None, 3, None, 1, None, None, 2, None, 0, None]],
        perc={1: "x.x.xx.x.x.x", 2: "B.x.T.Bx.T.x"},                       # 3 contre 2 sous la figure
        drums={**WEST, "B": ("skin", dict(f=60, drop=0.3, decay=8), "doundoun"), "x": ("shaker", dict(), "hochet")},
        pans={"lead": (-0.35, 0.35), "accomp": 0.4, "bass": 0.0}),
    "swahili": Palette(
        "swahili", "Côte swahilie (Kilwa, Zanzibar, Mombasa) : oud, qanun en arpèges, ngoma, hochets",
        lead="oud", accomp="valiha", accent="skin", ticks=16,
        scales={"mineur": [0, 2, 3, 5, 7, 8, 10], "majeur": [0, 2, 4, 5, 7, 9, 10], "sauta": [0, 1, 4, 5, 7, 8, 10]},
        leads=[[[0, None, 2, 3, 4, None, 3, 2, 0, None, 2, 3, 4, 5, 4, None], [4, None, 3, 2, 1, None, 2, 0, -1, None, 0, 1, 2, None, 0, None]],
               [[2, 3, 4, None, 4, 3, 2, None, 1, 2, 3, None, 3, 2, 0, None], [0, 1, 2, None, 2, 1, 0, None, -1, 0, 1, None, 0, None, None, None]]],
        accomps=[[0, None, 4, None, 7, None, 4, None] * 2, [-1, None, 3, None, 6, None, 3, None] * 2],
        perc={1: "x.x.x.x.x.x.x.x.", 2: "B..xT.x.B.xxT.x."},
        drums={**WEST, "B": ("skin", dict(f=80, drop=0.3, decay=10), "doundoun"), "x": ("shaker", dict(), "hochet")},
        pans={"lead": (-0.2, 0.2), "accomp": -0.5, "bass": 0.0}, octave=0),
}
DEFAULT = "sahel"

# Mots qui désignent la région (titre, légende, texte) : le premier trouvé l'emporte, par nombre d'occurrences.
REGION_WORDS = {
    "sahel": ["mali", "mandingue", "manding", "soundiata", "sundiata", "mansa", "kankan", "tombouctou", "djenne", "gao",
              "songhai", "askia", "ghana ancien", "empire du ghana", "koumbi", "wagadou", "kanem", "bornou", "haoussa",
              "sokoto", "macina", "toucouleur", "el hadj omar", "samory", "wolof", "djolof", "senegal", "tekrour", "mossi",
              # XXe siècle
              "sankara", "burkina", "burkina faso", "haute-volta", "ouagadougou", "bamako", "modibo keita", "niger", "niamey",
              "dakar", "senghor", "guinee", "conakry", "sekou toure", "mauritanie", "aes"],
    "golfe": ["dahomey", "danxome", "abomey", "behanzin", "ghezo", "glele", "ouidah", "benin", "yoruba", "oyo", "ife",
              "ashanti", "asante", "kumasi", "akan", "fante", "edo", "igbo", "nri", "porto-novo", "togo", "agoji",
              "agojie", "amazones",
              # XXe siècle
              "nkrumah", "accra", "gold coast", "cote de l'or", "nigeria", "lagos", "biafra", "cote d'ivoire", "abidjan",
              "houphouet", "houphouet-boigny", "liberia", "sierra leone"],
    "ethiopie": ["ethiopie", "abyssinie", "aksoum", "axoum", "lalibela", "menelik", "adoua", "adwa", "gondar", "zagwe",
                 "tewodros", "taytu", "haile selassie", "erythree", "somalie", "harar", "saba"],
    "australe": ["zimbabwe", "mutapa", "monomotapa", "mapungubwe", "zoulou", "zulu", "shaka", "cetshwayo", "isandlwana",
                 "xhosa", "sotho", "moshoeshoe", "ndebele", "lobengula", "swazi", "botswana", "mozambique", "angola",
                 "njinga", "ndongo", "matamba", "mandela", "afrique du sud", "sud-africain", "sud-africaine", "apartheid",
                 "pretoria", "johannesburg", "soweto", "robben island", "sharpeville", "rivonia", "namibie", "herero",
                 "rhodesie", "zambie", "lesotho"],
    "madagascar": ["madagascar", "merina", "ranavalona", "radama", "andrianampoinimerina", "sakalava", "betsileo",
                   "antananarivo", "imerina", "malgache"],
    "nord": ["carthage", "hannibal", "numidie", "massinissa", "jugurtha", "berbere", "amazigh", "almoravide",
             "almohade", "maroc", "fes", "marrakech", "kairouan", "tunisie", "algerie", "kahina", "egypte", "pharaon",
             "nubie", "koush", "kerma", "meroe", "kandake", "napata", "soudan", "mamelouk",
             "nasser", "suez", "le caire", "alexandrie", "port-said", "libye", "tripoli", "alger", "abd el-krim", "rif"],
    "centre": ["kongo", "congo", "mbanza", "kimpa vita", "nzinga a nkuwu", "kuba", "luba", "lunda", "tio", "teke",
               "bakongo", "lumumba", "leopoldville", "kinshasa", "brazzaville", "katanga", "zaire", "mobutu", "centrafrique",
               "bangui", "zande", "cameroun", "bamoun", "njoya", "foumban", "gabon", "tchad", "baguirmi", "ouaddai"],
    "swahili": ["swahili", "kilwa", "zanzibar", "mombasa", "lamu", "malindi", "sofala", "pate", "tanzanie", "kenya",
                "omanais", "seyyid said", "sultan said", "mau mau", "nairobi", "nyerere", "dar es salaam", "tippu tip", "bouganda", "buganda", "kabaka", "rwanda", "burundi", "ouganda"],
}


def _fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def infer_region(plan: dict) -> str:
    """Région de la musique : `music.region` ; sinon la région la plus citée dans le titre (compte triple) et le texte."""
    reg = (plan.get("music") or {}).get("region")
    if reg in PALETTES:
        return reg
    head = _fold(" ".join([plan.get("title", ""), plan.get("caption", ""), plan.get("end_title", "")]))
    body = _fold(" ".join(ln.get("text", "") for ln in plan.get("lines", [])))
    score = {}
    for r, words in REGION_WORDS.items():
        n = 0
        for w in words:
            pat = r"\b" + re.escape(w) + r"\b"
            n += 3 * len(re.findall(pat, head)) + len(re.findall(pat, body))
        score[r] = n
    best = max(score, key=score.get)
    return best if score[best] > 0 else DEFAULT


def get(name: str) -> Palette:
    return PALETTES.get(name, PALETTES[DEFAULT])
