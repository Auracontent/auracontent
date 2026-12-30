"""Style « suisse » du Fric en Clair (30/12/2026, demande du créateur) : graphisme suisse animé, sans bonhomme.

Une grille, une seule police (Archivo), du papier, du noir, et UN rouge : l'argent qui part. Tout arrive d'un coup sec, rien ne
rebondit, rien n'apparaît en fondu. Le rouge passe d'une scène à l'autre : c'est lui qu'on suit. La phrase dite est posée dans la
mise en page et s'écrit avec la voix. `"theme": "suisse"` dans plan.json ; scènes décrites dans docs/finance.md, section 9.

Principes repris de l'école suisse et du style « Swiss Motion Graphics » de Lemo-Opuscar (LemoLab, code MIT) ; code écrit pour ce moteur.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image, ImageDraw, ImageFont

if TYPE_CHECKING:
    from auracontent.channels.finance.timeline import Timeline

SINCE = "2027-01-01"                 # épisodes datés de ce jour ou après : style obligatoire
FONT = Path(__file__).resolve().parents[3] / "assets" / "finance" / "fonts" / "Archivo-Variable.ttf"
PAPIER, BLANC, NOIR, ROUGE = (234, 233, 229), (255, 255, 255), (17, 17, 17), (227, 6, 19)
FONDS = {"papier": (PAPIER, NOIR, (211, 210, 204), (110, 109, 102)), "blanc": (BLANC, NOIR, (222, 222, 218), (110, 109, 102)),
         "noir": (NOIR, BLANC, (52, 52, 52), (170, 169, 163))}       # fond, encre, grille, gris du texte
TYPES = ("barres", "mots", "chiffre", "carres", "tableau", "face", "citation", "objets", "preuve", "fin")
MARQUE = "Le Fric en Clair"
MENTION = "Contenu pédagogique, pas un conseil en investissement."
PASSE = 0.35                         # le rouge glisse de sa place d'avant à sa nouvelle place
MISE = {"vertical": {"size": (1080, 1920), "m": 72, "tete": 150, "art": (72, 250, 1008, 1070), "filet": 1128, "phrase": (72, 1212, 858), "corps": 70, "rangs": 4},
        "paysage": {"size": (1920, 1080), "m": 96, "tete": 64, "art": (96, 160, 1824, 800), "filet": 846, "phrase": (96, 922, 1728), "corps": 60, "rangs": 2}}


def sec(p: float) -> float:
    """cubic-bezier(.7, 0, .2, 1) : un claquement."""
    if p <= 0:
        return 0.0
    if p >= 1:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(22):
        s = (lo + hi) / 2
        if 3 * (1 - s) ** 2 * s * .7 + 3 * (1 - s) * s * s * .2 + s ** 3 < p:
            lo = s
        else:
            hi = s
    return 3 * (1 - s) * s * s + s ** 3


@lru_cache(maxsize=256)
def police(corps: int, graisse: int = 800) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT), corps)
    f.set_variation_by_axes([graisse, 100])
    return f


@lru_cache(maxsize=512)
def encre(texte: str, corps: int, graisse: int = 800) -> Image.Image:
    """Le texte en masque, approche serrée dans les grands corps, coupé au plus près de l'encre."""
    f = police(corps, graisse); serre = -0.035 * corps if corps >= 90 else 0
    larg = int(f.getlength(texte) + abs(serre) * len(texte) + corps * .4)
    im = Image.new("L", (larg, int(corps * 1.5))); d = ImageDraw.Draw(im); x = corps * .1
    for i, c in enumerate(texte):
        d.text((x, corps * 1.1), c, font=f, fill=255, anchor="ls")
        x += (f.getlength(texte[i:i + 2]) - f.getlength(texte[i + 1:i + 2]) if i + 1 < len(texte) else 0) + serre
    b = im.getbbox() or (0, 0, 1, 1)
    out = im.crop((b[0], 0, b[2], im.height)); out.info["haut"], out.info["bas"] = b[1], b[3]
    return out


def corps_max(textes: list[str], larg: float, haut: float, maxi: int, graisse: int = 800, inter: float = .92) -> int:
    """Le plus grand corps pour que toutes les lignes tiennent dans largeur x hauteur."""
    lo, hi = 16, maxi
    while lo < hi:
        c = (lo + hi + 1) // 2
        w = max(encre(t, c, graisse).width for t in textes)
        a, z = encre(textes[0], c, graisse).info["haut"], encre(textes[-1], c, graisse).info["bas"]
        if w <= larg and (len(textes) - 1) * c * inter + z - a <= haut:
            lo = c
        else:
            hi = c - 1
    return lo


class Renderer:
    """Même interface que frames.Renderer (W, H, scenes, at, frame), pour cli.py."""

    def __init__(self, episode: Path, tl: Timeline):
        self.ep, self.tl = episode, tl
        self.fmt = tl.plan.get("format", "vertical"); self.M = MISE[self.fmt]
        self.W, self.H = self.M["size"]
        raw = tl.plan["scenes"]
        self.scenes = [{**s, "t0": tl.t(s["from"]), "t1": tl.t(raw[i + 1]["from"]) if i + 1 < len(raw) else tl.dur}
                       for i, s in enumerate(raw)]
        self._memo: dict[int, tuple | None] = {}
        self.place: tuple | None = None

    def at(self, sc: dict, ref, defaut: float) -> float:
        return self.tl.t(ref) if ref is not None else sc["t0"] + defaut

    def ats(self, sc: dict, n: int, debut: float, pas: float) -> list[float]:
        out = [self.tl.t(a) for a in sc["at"]] if sc.get("at") else [sc["t0"] + debut + pas * i for i in range(n)]
        out[0] = min(out[0], sc["t0"] + 0.1)                      # jamais d'écran vide : le premier élément ouvre la scène
        return out

    # ---------- image ----------
    def frame(self, fi: int) -> np.ndarray:
        t = fi / 30.0
        i = max([k for k, s in enumerate(self.scenes) if s["t0"] <= t + 1e-6] or [0])
        return np.asarray(self._image(i, t))

    def _image(self, i: int, t: float) -> Image.Image:
        s = self.scenes[i]
        self.fond, self.encre, self.trame, self.gris = FONDS[s.get("fond", "papier")]
        self.im = Image.new("RGB", (self.W, self.H), self.fond); self.d = ImageDraw.Draw(self.im)
        self.s, self.t, self.u, self.i, self.place, self.pris = s, t, t - s["t0"], i, None, False
        self._tete()
        getattr(self, "_" + s["type"])(s)
        if s["type"] != "fin":
            self._phrase(t)
        return self.im

    def _avant(self) -> tuple | None:
        """Où était le rouge à la fin de la scène précédente."""
        if self.i == 0:
            return None
        if self.i not in self._memo:
            r = Renderer.__new__(Renderer); r.__dict__.update(self.__dict__); r._memo = {k: None for k in range(len(self.scenes))}
            r._image(self.i - 1, self.s["t0"] - 0.02)
            self._memo[self.i] = r.place
        return self._memo[self.i]

    # ---------- outils ----------
    def pave(self, x, y, w, h, c) -> None:
        if w >= 1 and h >= 1:
            self.d.rectangle([round(x), round(y), round(x + w) - 1, round(y + h) - 1], fill=c)

    def rouge(self, x, y, w, h, k: float = 1.0, sens: str = "x") -> None:
        """Le rouge de la scène. À l'entrée, il vient de sa place d'avant ; sinon il s'ouvre dans le `sens` donné."""
        premier, self.pris = not self.pris, True
        if premier:
            self.place = (x, y, w, h)
            a = self._avant() if self.u < PASSE else None
            if a:
                v = sec(self.u / PASSE); x, y, w, h = (p + (q - p) * v for p, q in zip(a, (x, y, w, h), strict=True)); k = 1
        self.pave(x, y, w * k if sens == "x" else w, h * k if sens == "y" else h, ROUGE)

    def ecrit(self, texte, x, base, corps, c=None, k: float = 1.0, graisse: int = 800, droite: bool = False) -> int:
        """Texte calé sur sa ligne de base ; `k` < 1 : il monte derrière un cache (jamais de fondu)."""
        if k <= 0 or not texte:
            return 0
        m = encre(str(texte), int(corps), graisse); y = base - corps * 1.1
        if droite:
            x -= m.width
        if k < 1:
            bas = min(m.height, m.info["bas"] + 4); dy = int((1 - k) * (bas - m.info["haut"]))
            m = m.crop((0, 0, m.width, bas - dy)); y += dy
        self.im.paste(c or self.encre, (round(x), round(y)), m)
        return m.width

    def vient(self, quand: float, duree: float = 0.25) -> float:
        return 1.0 if quand <= 0.02 else sec((self.t - quand) / duree + 0.01) if self.t >= quand else 0.0

    def _tete(self) -> None:
        m, y = self.M["m"], self.M["tete"]
        self.pave(m, y, self.W - 2 * m, 3, self.encre)
        self.ecrit(MARQUE, m, y + 50, 32, graisse=700)
        self.ecrit(self.tl.plan.get("sujet", ""), m + (self.W - 2 * m) / 2, y + 50, 32, self.gris, graisse=500)

    def _grille(self, cols: int = 6) -> None:
        x0, y0, x1, y1 = self.M["art"]
        for i in range(cols + 1):
            self.pave(x0 + (x1 - x0 - 2) * i / cols, y0, 2, (y1 - y0) * (1 if self.i == 0 else sec(self.u / .4 - i * .04)), self.trame)

    def _phrase(self, t: float) -> None:
        cur = next((k for k in range(len(self.tl.lines) - 1, -1, -1) if self.tl.lines[k][0] - .12 <= t), 0)
        t0, t1, texte = self.tl.lines[cur]; x0, base, larg = self.M["phrase"]; corps = self.M["corps"]
        mots = self._mots_dits(cur)
        while True:
            f = police(corps, 700); rangs, ligne, esp = [], [], f.getlength(" ") * 1.25
            for a, w in mots:
                if ligne and sum(f.getlength(z[1]) + esp for z in ligne) + f.getlength(w) > larg:
                    rangs.append(ligne); ligne = []
                ligne.append((a, w))
            rangs.append(ligne)
            if len(rangs) <= self.M["rangs"] or corps < 40:
                break
            corps -= 4
        self.pave(self.M["m"], self.M["filet"], (self.W - 2 * self.M["m"]) * (1 if cur == 0 else sec((t - t0 + .12) / .25)), 4, self.encre)
        for j, r in enumerate(rangs):
            x, y = x0, base + j * corps * 1.17
            for a, w in r:                                        # 1re image : la phrase est déjà commencée
                k = 1.0 if cur == 0 and a < t0 + .7 else sec((t - a + .1) / .16)
                if k > 0:
                    self.ecrit(w, x, y, corps, k=k, graisse=700)
                x += f.getlength(w) + esp

    def _mots_dits(self, cur: int) -> list[tuple[float, str]]:
        """(instant, mot) : la typographie de la phrase est gardée (« : », guillemets, « 960 € » jamais coupés)."""
        t0, t1, texte = self.tl.lines[cur]; nb = lambda x: len(re.findall(r"\w", x))      # noqa: E731
        texte = re.sub(r"« ", "«\u00a0", re.sub(r" (?=[:;!?»€%])", "\u00a0", texte)); vus, dits = 0, []
        for a, _b, w in self.tl.words:
            if t0 - 1e-3 <= a < t1 + 1e-3:
                dits.append((vus, a)); vus += nb(w)
        out, vus = [], 0
        for m in re.split(r"[ \n\t]+", texte.strip()):
            out.append((max([a for n, a in dits if n <= vus] or [t0]), m)); vus += nb(m)
        return out

    # ---------- scènes ----------
    def _barres(self, s) -> None:
        self._grille(); x0, y0, x1, y1 = self.M["art"]; w, h = x1 - x0, y1 - y0
        titre = s.get("titre") or []; vals = [float(v) for v in s["valeurs"]]; n = len(vals)
        if titre and self.fmt == "vertical":
            c = corps_max(titre, w, h * .40, 190); yb = y0 + 10
            for j, l in enumerate(titre):
                self.ecrit(l, x0, yb + c * (.86 + j * .9), c, k=self.vient(s["t0"]) if self.i else 1)
            y0 += int(c * (.95 + .9 * (len(titre) - 1)) + c * .28)
        elif titre:
            c = corps_max(titre, w * .44, h * .6, 190)
            for j, l in enumerate(titre):
                self.ecrit(l, x0, y0 + c * (.9 + j * .9), c, k=self.vient(s["t0"]) if self.i else 1)
            x0 += w * .5; w = x1 - x0
        noms, montre = s.get("noms") or [], s.get("montre") or []
        sup, inf = max(0.0, *vals, float(s.get("seuil") or 0)), max(0.0, *(-v for v in vals))
        dessus, dessous = (50 if montre else 6), (46 if noms else 6)
        utile = y1 - y0 - dessus - dessous - (40 if montre and inf else 0); ech = utile / ((sup + inf) or 1); zero = y0 + dessus + sup * ech
        pas = w / n; larg = pas - (16 if n <= 8 else 8); ats = self.ats(s, n, .05, .14); rg = s.get("rouge")
        ordre = sorted(range(n), key=lambda i: i == rg)             # le rouge par-dessus
        for i in ordre:
            k = 1.0 if self.i == 0 and i == 0 else self.vient(ats[i]); v = vals[i] * ech * k; bx = x0 + i * pas
            if k <= 0:
                continue
            if i == rg:
                self.rouge(bx, zero - max(v, 0), larg, abs(v))
            else:
                self.pave(bx, zero - max(v, 0), larg, abs(v), self.encre)
            if i < len(montre) and montre[i]:
                c = min(44, corps_max([str(montre[i])], larg, 60, 60)); yy = zero - v - 14 if v >= 0 else zero - v + c
                self.ecrit(montre[i], bx, yy, c, ROUGE if i == rg and self.fond != NOIR else None, k)
            if i < len(noms) and noms[i]:
                self.ecrit(noms[i], bx, (y1 - 8), min(32, corps_max([str(noms[i])], larg, 60, 60, 600)), self.gris, k, 600)
        self.pave(x0, zero, w, 4, self.encre)
        if s.get("seuil") is not None:
            k = (self.t - self.at(s, s.get("seuil_at"), .8)) / .9; y = zero - float(s["seuil"]) * ech      # la seule ligne lente
            if k > 0:
                self.pave(x0, y - 4, w * min(1.0, k), 9, ROUGE)
                if s.get("seuil_nom") and k >= 1:
                    e = encre(s["seuil_nom"], 40, 800); self.pave(x1 - e.width - 36, y - 62, e.width + 36, 58, ROUGE)
                    self.ecrit(s["seuil_nom"], x1 - e.width - 18, y - 19, 40, BLANC, self.vient(self.t - .3))

    def _mots(self, s) -> None:
        self._grille(); x0, y0, x1, y1 = self.M["art"]; w, h = x1 - x0, y1 - y0
        mots = s["mots"]; ats = self.ats(s, len(mots), .1, .35)
        if s.get("debout"):                                       # les mots montent le long de la grille, le rouge à droite
            c = corps_max(mots, h, w * .52, 400, inter=1.02); d = min(w * .46, h * .6)
            self.rouge(x1 - d, y0 + 10, d, d)
            for j, l in enumerate(mots):
                k = self.vient(ats[j], .32)
                if k > 0:
                    m = encre(l, c); lx = int(m.width * k); m = m.crop((m.width - lx, 0, m.width, m.height)).rotate(90, expand=True)
                    self.im.paste(self.encre, (round(x0 + j * c * 1.0 - c * .25), round(y1 - lx)), m)
            return
        c = corps_max(mots, w - (44 if s.get("rouge") is not None else 0), h * .93, 330, inter=1.04); haut = c * 1.1 - encre(mots[0], c).info["haut"]
        for j, l in enumerate(mots):
            base = y0 + h * .04 + haut + j * c * 1.04; k = self.vient(ats[j]) if self.i or j else 1.0
            if s.get("rouge") == j and k > 0:
                self.rouge(x0, base - c * .82, encre(l, c).width + 44, c * .82 + max(c * .16, encre(l, c).info["bas"] - c * 1.05), k); self.ecrit(l, x0 + 20, base, c, BLANC, k)
            else:
                self.ecrit(l, x0, base, c, k=k)

    def _chiffre(self, s) -> None:
        self._grille(); x0, y0, x1, y1 = self.M["art"]; w, h = x1 - x0, y1 - y0
        val, un = str(s["valeur"]), str(s.get("unite", "")); plein = s.get("plein", True); note = s.get("note")
        if plein:
            self.rouge(x0, y0, w, h)
        b = 28 if plein else 0; t0 = self.at(s, s.get("valeur_at"), .1); k = self.vient(t0, .3) if self.i else 1.0
        cu = int(min(h * .22, w * .2)) if un else 0; wu = encre(un, cu).width + 26 if un else 0
        haut = h - 2 * b - (92 if note else 0)
        c = corps_max([val], w - 2 * b - wu, haut, 1500); e = encre(val, c); base = y0 + b + haut - (e.info["bas"] - c * 1.1)
        cou = NOIR if plein else self.encre
        self.ecrit(val, x0 + b, base, c, cou, k)
        if un and k > .5:
            ue = encre(un, cu); self.ecrit(un, x0 + b + e.width + 26, base - (c * 1.1 - e.info["haut"]) + (cu * 1.1 - ue.info["haut"]), cu, cou, self.vient(t0 + .12))
        if note:
            self.ecrit(note, x0 + b, y1 - 24, corps_max([note], w - 2 * b, 80, 50, 700), cou, self.vient(self.at(s, s.get("note_at"), .5)), 700)

    def _carres(self, s) -> None:
        """Chaque carré rouge vaut une somme : on voit le total se remplir."""
        x0, y0, x1, y1 = self.M["art"]; w, h = x1 - x0, y1 - y0; n = int(s["n"]); g = min(5, n); gros = n <= 10
        tot = str(s.get("total", "")); un = str(s.get("unite", "€")); vaut = str(s["vaut"])
        q = 26; e = encre(f"= {vaut}", 32, 700).width; ty = self.M["tete"] + 50
        self.pave(x1 - e - q - 12, ty - q, q, q, ROUGE); self.ecrit(f"= {vaut}", x1 - e, ty, 32, graisse=700)
        gauche = self.fmt == "paysage"; bx0 = x0 + w * .48 if gauche else x0; bw = x1 - bx0
        t0 = self.at(s, s.get("carres_at"), .05); dur = float(s.get("secondes", min(2.2, .5 + n * .07)))
        fait = n if self.t >= t0 + dur else max(0, int(n * (self.t - t0) / dur) + 1) if self.t >= t0 else 0
        if gros:
            rangs = -(-n // g); c = min((bw - 16 * (g - 1)) / g, ((h if gauche else h * .45) - 16 * (rangs - 1)) / rangs); by = y1 - rangs * c - 16 * (rangs - 1)
            for i in range(fait):
                (self.rouge if i == 0 else lambda *a: self.pave(*a, ROUGE))(bx0 + (i % g) * (c + 16), by + (i // g) * (c + 16), c, c)
                if c > 90 and (i or self.u > PASSE):
                    nb = re.sub(r"[^\d,]", "", vaut); self.ecrit(nb, bx0 + (i % g) * (c + 16) + 14, by + (i // g) * (c + 16) + c - 18, int(c * .36), NOIR)
        else:                                                     # paquets de dix
            grp = -(-n // 10); cols = 3 if grp > 4 else 2 if grp > 1 else 1; rg = -(-grp // cols); esp, p = 26, 4
            c = min(((bw - esp * (cols - 1)) / cols - p * 4) / 5, (((h if gauche else h * .52) - esp * (rg - 1)) / rg - p) / 2)
            lw, lh = 5 * c + 4 * p, 2 * c + p; by = y1 - rg * lh - (rg - 1) * esp
            for i in range(fait):
                j, r = divmod(i, 10); X = bx0 + (j % cols) * (lw + esp) + (r % 5) * (c + p); Y = by + (j // cols) * (lh + esp) + (r // 5) * (c + p)
                (self.rouge if i == 0 else lambda *a: self.pave(*a, ROUGE))(X, Y, c, c)
        if tot:
            zw = w * .44 if gauche else w; zh = h if gauche else by - y0 - 30; cu = int(min(zh * .24, zw * .16)); ue = encre(un, cu)
            c = corps_max([tot], zw - ue.width - 22, zh, 1200); k = self.vient(self.at(s, s.get("total_at"), dur * .7), .3); m = encre(tot, c)
            base = (y1 if gauche else by - 30) - (m.info["bas"] - c * 1.1); self.ecrit(tot, x0, base, c, k=k)
            if k >= .9:
                self.ecrit(un, x0 + m.width + 22, base - (c * 1.1 - m.info["haut"]) + (cu * 1.1 - ue.info["haut"]), cu)

    def _tableau(self, s) -> None:
        x0, y0, x1, y1 = self.M["art"]; w = x1 - x0; lignes = s["lignes"]; vals = s.get("valeurs") or []; n = len(lignes); rg = s.get("rouge")
        if s.get("titre"):
            c = corps_max([s["titre"]], w, 190, 220); self.ecrit(s["titre"], x0, y0 + c * .86, c, k=self.vient(s["t0"]) if self.i else 1); y0 += int(c * 1.12)
        h = min(150, (y1 - y0) / n); ats = self.ats(s, n, .15, .16); tr = self.at(s, s.get("rouge_at"), .3 + .2 * n)
        cv = min([46] + [corps_max([str(v)], w * .34, 80, 60) for v in vals if v]); ct = min([int(h * .46), 60] + [corps_max([l], w * (.62 if any(vals) else .98), 90, 70) for l in lignes])
        allume = rg is not None and self.t >= tr
        for i, l in enumerate(lignes):
            y = y0 + i * h; k = self.vient(ats[i])
            if i == rg and allume:
                self.rouge(0, y, self.W, h, sec((self.t - tr) / .35)); cou = NOIR
            else:
                cou = self.gris if allume else self.encre
            self.pave(x0, y, w * k, 3, self.encre)
            self.ecrit(l, x0, y + h * .64, ct, cou, k, 800 if i == rg else 600)
            if i < len(vals) and vals[i]:
                self.ecrit(vals[i], x1, y + h * .64, cv, cou, k, 800, droite=True)
        self.pave(x0, y0 + n * h, w * self.vient(ats[-1]), 3, self.encre)

    def _face(self, s) -> None:
        """Deux montants face à face ; `rouge` : celui qui coûte."""
        x0, y0, x1, y1 = self.M["art"]; w, h = x1 - x0, y1 - y0; ats = self.ats(s, 2, .05, .8); col = self.fmt == "paysage"
        for j, p in enumerate((s["gauche"], s["droite"])):
            bw, bh = ((w - 24) / 2, h) if col else (w, (h - 24) / 2); X, Y = (x0 + j * (bw + 24), y0) if col else (x0, y0 + j * (bh + 24))
            k = 1.0 if self.i == 0 and j == 0 else self.vient(ats[j], .3)
            if k <= 0:
                continue
            red = s.get("rouge") == j
            if red:
                self.rouge(X, Y, bw, bh, k)
            else:
                self.pave(X, Y, bw * k, bh, self.encre)
            cou = NOIR if red else self.fond; nom = str(p.get("nom", "")); v = str(p["valeur"])
            c = corps_max([v], bw - 56, bh - 120, 700); m = encre(v, c); self.ecrit(v, X + 26, Y + 28 + c * 1.1 - m.info["haut"], c, cou, k)
            self.ecrit(nom, X + 28, Y + bh - 28, corps_max([nom], bw - 56, 60, 46, 700) if nom else 40, cou, k, 700)

    def _citation(self, s) -> None:
        x0, y0, x1, y1 = self.M["art"]; w, h = x1 - x0, y1 - y0 - 80; texte = s["texte"]; sur = s.get("surligne", "")
        ia = texte.find(sur) if sur else -1; pos, mots = 0, []
        for m in texte.split():
            a = texte.index(m, pos); pos = a + len(m); mots.append((m, ia >= 0 and a < ia + len(sur) and pos > ia))
        c = 150
        while True:
            f = police(c); e = f.getlength(" "); rangs, r, l = [], [], 0.0
            for m, z in mots:
                q = f.getlength(m)
                if r and l + q > w:
                    rangs.append(r); r, l = [], 0.0
                r.append((m, z, l, q)); l += q + e
            rangs.append(r)
            if (len(rangs) * c * 1.12 <= h and max(x[-1][2] + x[-1][3] for x in rangs) <= w) or c <= 34:
                break
            c -= 4
        ks = (self.t - self.at(s, s.get("surligne_at"), 1.0)) / float(s.get("surligne_seconds", .8)); tot = sum(1 for x in rangs for y in x if y[1]) or 1; vu = 0
        for j, r in enumerate(rangs):
            base = y0 + c * (.95 + j * 1.12); k = 1.0 if self.i == 0 else self.vient(s["t0"] + .08 * j)
            for m, z, l, q in r:
                if z:
                    kk = min(1.0, max(0.0, ks * tot - vu)); vu += 1
                    if kk > 0:
                        suite = e if any(y[1] and y[2] > l for y in r) else 0
                        (self.rouge if vu == 1 else lambda *a: self.pave(*a, ROUGE))(x0 + l - 4, base - c * .82, (q + suite + 8) * kk, c * 1.02)
                self.ecrit(m, x0 + l, base, c, k=k)
        self.ecrit(s["source_nom"], x0, y1 - 10, 34, self.gris, self.vient(s["t0"] + .4), 500)

    def _objets(self, s) -> None:
        """1 à 3 objets du quotidien (dessins.py), posés sur la même ligne ; `de` / `a` : un montant qui défile."""
        from .dessins import dessin
        self._grille(); x0, y0, x1, y1 = self.M["art"]; w, h = x1 - x0, y1 - y0; objs = s["objets"]; n = len(objs); titre = s.get("titre") or []
        if titre and self.fmt == "paysage":                       # les mots à gauche, l'objet à droite
            c = corps_max(titre, w * .52, h * .8, 210, inter=1.0); a = c * 1.1 - encre(titre[0], c).info["haut"]
            for j, l in enumerate(titre):
                self.ecrit(l, x0, y0 + 14 + a + j * c, c, k=self.vient(self.at(s, s.get("titre_at"), .1) + .14 * j) if self.i else 1)
            x0 += w * .58; w = x1 - x0
        elif titre:
            c = corps_max(titre, w, h * .34, 170, inter=1.0); a = c * 1.1 - encre(titre[0], c).info["haut"]
            for j, l in enumerate(titre):
                self.ecrit(l, x0, y0 + 10 + a + j * c, c, k=self.vient(s["t0"] + .1 * j) if self.i else 1)
            y0 += int(a + len(titre) * c + 10); h = y1 - y0
        pile = self.fmt == "vertical" and n > 1                   # Short : l'un sous l'autre, le nom en grand à côté
        nom = 58 if any(o.get("nom") for o in objs) and not pile else 0; pas = w / n
        cote = int(min(h / n - 18, w * .42)) if pile else int(min(pas - 24, h - nom - 8)); ats = self.ats(s, n, .05, .45)
        for i, o in enumerate(objs):
            k = 1.0 if self.i == 0 and i == 0 else self.vient(ats[i], .3)
            if k <= 0:
                continue
            champs = {q: o[q] for q in ("montant", "titre", "lignes", "total", "rouge") if q in o}
            if "a" in o:
                v = sec((self.t - self.at(s, o.get("compte_at"), .4)) / 1.1); val = o["de"] + (o["a"] - o["de"]) * v
                champs["montant"] = f"{val:,.0f}".replace(",", " ").replace("-", "\u2212") + " €"; champs["rouge"] = val < 0
            if o.get("lignes_at"):                                # le relevé s'imprime ligne à ligne
                champs["lignes"] = [l for l, a in zip(o["lignes"], o["lignes_at"], strict=True) if self.t >= self.tl.t(a)]
                if o.get("total_at") and self.t < self.tl.t(o["total_at"]):
                    champs.pop("total", None)
            im = dessin(o["objet"], cote, **champs); bas = y1 - nom; vu = int(cote * k)
            im = im.crop((0, 0, cote, max(1, vu))); X = x0 + i * pas + (pas - cote) / 2 * (0 if n > 1 else 1)
            if pile:
                y = y0 + i * h / n; self.im.paste(im, (round(x0), round(y + (1 - k) * 60)), im); lib = str(o.get("nom") or "")
                if lib:
                    self.ecrit(lib, x0 + cote + 36, y + cote * .60, corps_max([lib], w - cote - 36, cote, 96), None, self.vient(ats[i] + .1))
                self.pave(x0, y + h / n - 6, w * k, 3, self.trame)
                continue
            self.im.paste(im, (round(X), round(bas - vu)), im)
            if o.get("nom"):
                self.ecrit(o["nom"], X, y1 - 10, corps_max([o["nom"]], pas - 24, 60, 40, 700), None, self.vient(ats[i] + .15), 700)

    def _preuve(self, s) -> None:
        """Le texte exact d'une source sur sa feuille, puis d'un coup sec on s'approche de la ligne qui compte."""
        x0, y0, x1, y1 = self.M["art"]; w, h = x1 - x0, y1 - y0; pr = self.at(s, s.get("zoom_at"), 1.6); z = sec((self.t - pr) / .4)
        L = 1240 if self.fmt == "paysage" else 1000; c = 56; f = police(c, 600); texte, sur = s["texte"], s.get("surligne", ""); ia = texte.find(sur) if sur else -1
        marge = 70; rangs, r, l, pos = [], [], 0.0, 0; e = f.getlength(" ")
        for m in texte.split():
            a = texte.index(m, pos); pos = a + len(m); q = f.getlength(m)
            if r and l + q > L - 2 * marge:
                rangs.append(r); r, l = [], 0.0
            r.append((m, ia >= 0 and a < ia + len(sur) and pos > ia, l, q)); l += q + e
        rangs.append(r); tete = 250; Hf = tete + len(rangs) * 78 + 150
        page = Image.new("RGB", (L, Hf), BLANC); d = ImageDraw.Draw(page); d.rectangle([0, 0, L, 14], fill=NOIR)
        d.text((marge, 100), s["source_nom"], font=police(44, 800), fill=NOIR, anchor="ls"); d.text((marge, 156), s.get("reference", ""), font=police(34, 500), fill=(110, 109, 102), anchor="ls")
        d.rectangle([marge, 184, L - marge, 187], fill=NOIR); ks = (self.t - self.at(s, s.get("surligne_at"), 2.2)) / float(s.get("surligne_seconds", 1.0))
        tot = sum(1 for g in rangs for m in g if m[1]) or 1; vu = 0; bande = []
        for j, g in enumerate(rangs):
            y = tete + j * 78 + 40
            for m, su, lx, q in g:
                if su:
                    kk = min(1.0, max(0.0, ks * tot - vu)); vu += 1; bande.append(y)
                    if kk > 0:
                        fin = e if any(b[1] and b[2] > lx for b in g) else 6
                        d.rectangle([marge + lx - 6, y - 50, marge + lx - 6 + (q + fin + 6) * kk, y + 17], fill=ROUGE)
                d.text((marge + lx, y), m, font=f, fill=BLANC if su and ks * tot > vu - .5 else NOIR, anchor="ls")
        d.text((marge, Hf - 48), "Extrait de la source, mis en page par la chaîne", font=police(26, 500), fill=(150, 149, 143), anchor="ls")
        e0 = min(h / Hf, w * .8 / L); e1 = w / L; ech = e0 + (e1 - e0) * z; pe = self.vient(s["t0"], .3); cy = sum(bande) / len(bande) if bande else Hf / 2
        im = page.resize((round(L * ech), round(Hf * ech)), Image.LANCZOS); X = x0 + (w - im.width) / 2
        pres = y0 + (h - Hf * e1) / 2 if Hf * e1 <= h else min(y0, max(y1 - Hf * e1, (y0 + y1) / 2 - cy * e1))
        Y = (y0 + (h - Hf * e0) / 2) * (1 - z) + pres * z + (1 - pe) * h
        haut = max(0, round(y0 - Y)); bas = min(im.height, round(y1 - Y))
        self.pave(x0, y0, w, h, self.trame if self.fond != NOIR else (38, 38, 38))
        if bas > haut:
            self.im.paste(im.crop((0, haut, im.width, bas)), (round(X), round(Y) + haut))

    def _fin(self, s) -> None:
        m = self.M["m"]; W = self.W - 2 * m; y = self.M["tete"] + 110; rap = s.get("rappel") or []; u = s["t0"]
        fin = 1440 if self.fmt == "vertical" else 1000
        bloc = 330 if self.fmt == "vertical" else 260; yb = fin - bloc - 70
        if rap:
            pas = (yb - 30 - y) / len(rap) if self.fmt == "vertical" else yb - 60 - y
            large = W * .60 if self.fmt == "vertical" else W / len(rap) - 48; reste = pas - (30 if self.fmt == "vertical" else 80)
            c = min(corps_max([str(r["valeur"])], large, reste, 520) for r in rap)      # un seul corps : les montants se comparent
            for j, r in enumerate(rap):
                k = self.vient(u + .05 + .2 * j); v = str(r["valeur"])
                X, Y = (m, y + j * pas) if self.fmt == "vertical" else (m + j * W / len(rap), y)
                e = encre(v, c); base = Y + c * 1.1 - e.info["haut"]
                self.ecrit(v, X, base, c, k=k); note = str(r.get("note", ""))
                if self.fmt == "vertical":
                    self.ecrit(note, X + e.width + 26, base, corps_max([note], W - e.width - 26, 60, 42, 600) if note else 40, self.gris, k, 600)
                else:
                    self.ecrit(note, X, base + 60, corps_max([note], large, 60, 42, 600) if note else 40, self.gris, k, 600)
        t1 = u + .15 + .2 * len(rap); self.rouge(m, yb, W, bloc, 1.0 if self.t >= t1 or self._avant() else 0)
        self.ecrit(s.get("kicker", "la suite :"), m + 28, yb + 62, 40, NOIR, self.vient(t1 + .1), 700)
        mots, lignes = s["next"].split(), [s["next"]]
        c = corps_max(lignes, W - 56, bloc - 120, 120)
        for coupe in range(1, len(mots)):                         # sur deux lignes si c'est plus grand
            essai = [" ".join(mots[:coupe]), " ".join(mots[coupe:])]; cc = corps_max(essai, W - 56, bloc - 124, 120, inter=1.05)
            if cc > c:
                lignes, c = essai, cc
        for j, l in enumerate(lignes):
            self.ecrit(l, m + 28, yb + bloc - 34 - (len(lignes) - 1 - j) * c * 1.05 - c * .1, c, BLANC, self.vient(t1 + .2 + .1 * j))
        self.ecrit(MENTION, m, fin + 0, 27, self.gris, 1, 500)

    # ---------- bruitages ----------
    def cues(self) -> list[tuple[float, str, float]]:
        out = [(0.0, "hit.wav", .45)]
        for i, s in enumerate(self.scenes):
            k = s["type"]
            if i:
                out.append((s["t0"], "tap.wav", .4))
            if k in ("barres", "tableau", "mots"):
                n = len(s.get("valeurs") or []) if k == "barres" else len(s["lignes"] if k == "tableau" else s["mots"])
                out += [(a, "tap.wav", .25) for a in self.ats(s, n, .05 if k == "barres" else .15, .16)]
            if k == "barres" and s.get("seuil") is not None:
                out.append((self.at(s, s.get("seuil_at"), .8), "draw.wav", .3))
            if k == "chiffre":
                out.append((self.at(s, s.get("valeur_at"), .1), "hit.wav", .45))
            if k == "tableau" and s.get("rouge") is not None:
                out.append((self.at(s, s.get("rouge_at"), .3 + .2 * len(s["lignes"])), "hit.wav", .3))
            if k == "carres":
                n = min(12, int(s["n"])); d = float(s.get("secondes", min(2.2, .5 + int(s["n"]) * .07))); a = self.at(s, s.get("carres_at"), .05)
                out += [(a + d * j / n, "tap.wav", .22) for j in range(n)] + [(self.at(s, s.get("total_at"), d * .7), "hit.wav", .45)]
            if k == "objets":
                out += [(a, "tap.wav", .4) for a in self.ats(s, len(s["objets"]), .05, .45)]
                out += [(self.tl.t(a), "tap.wav", .3) for o in s["objets"] for a in o.get("lignes_at") or []]
                out += [(self.tl.t(o["total_at"]), "hit.wav", .4) for o in s["objets"] if o.get("total_at")]
            if k == "preuve":
                out += [(self.at(s, s.get("zoom_at"), 1.6), "hit.wav", .35), (self.at(s, s.get("surligne_at"), 2.2), "draw.wav", .35)]
            if k == "face":
                out += [(a, "hit.wav", .3) for a in self.ats(s, 2, .05, .8)]
            if k == "citation" and s.get("surligne"):
                out.append((self.at(s, s.get("surligne_at"), 1.0), "draw.wav", .3))
        return out


# ---------- règles (plan.py) ----------
def _nombre(x) -> float | None:
    m = re.fullmatch(r"-?\d+(?:[.,]\d+)?", re.sub(r"[\s\u00a0\u202f€%]", "", str(x)))
    return float(m.group().replace(",", ".")) if m else None


def _textes(v, n: int, long: int) -> bool:
    return isinstance(v, list) and 1 <= len(v) <= n and all(isinstance(x, str) and 0 < len(x) <= long for x in v)


LONG_QUESTION_MOTS = 90              # format long : LA question est posée dans les ~30 premières secondes
LONG_MOTS_PAR_SCENE = 24             # au plus : une image nouvelle toutes les ~8 s
LONG_PREUVES, LONG_OBJETS, LONG_REPERES = 3, 6, (3, 7)


def problemes_long(plan: dict) -> list[str]:
    """Format long (16:9) : une enquête, trois natures d'image, des chapitres."""
    errs, mots, question = [], 0, None; scenes, lines = plan["scenes"], plan["lines"]
    for ln in lines:
        mots += len(ln.get("text", "").split())
        if question is None and "?" in ln.get("text", ""):
            question = mots
    if question is None or question > LONG_QUESTION_MOTS:
        errs.append(f"format long : LA question de l'épisode est dite avant le {LONG_QUESTION_MOTS}e mot")
    n = {k: sum(s.get("type") == k for s in scenes) for k in TYPES}
    if n["preuve"] + n["citation"] < LONG_PREUVES:
        errs.append(f"format long : au moins {LONG_PREUVES} scènes « preuve » ou « citation » (le texte exact d'une source)")
    if n["objets"] < LONG_OBJETS:
        errs.append(f"format long : au moins {LONG_OBJETS} scènes « objets » (la vie de tous les jours, pas seulement des chiffres)")
    if len(scenes) < mots / LONG_MOTS_PAR_SCENE:
        errs.append(f"format long : {len(scenes)} scènes pour {mots} mots, il en faut au moins {int(mots / LONG_MOTS_PAR_SCENE) + 1}")
    rep = [ln["repere"] for ln in lines if str(ln.get("repere") or "").strip()]
    if not LONG_REPERES[0] <= len(rep) <= LONG_REPERES[1] or not str(lines[0].get("repere") or "").strip() or any(len(r) > 50 for r in rep):
        errs.append("format long : \"repere\" (chapitre YouTube, 50 signes) sur la 1re phrase et au début de chaque partie, 3 à 7 en tout")
    return errs


def problemes(plan: dict) -> list[str]:
    from .dessins import OBJETS
    errs = []; scenes = plan["scenes"]; sources = plan.get("sources") or {}; long = plan.get("format") == "paysage"
    if not 0 < len(str(plan.get("sujet") or "")) <= 24:
        errs.append("« sujet » : 1 à 24 signes, écrit en haut de l'image (« Frais bancaires »)")
    for j, s in enumerate(scenes):
        k = s.get("type"); e = lambda m, j=j, k=k: errs.append(f"scène {j} ({k}) : {m}")      # noqa: E731
        if k not in TYPES:
            errs.append(f"scène {j} : type {k!r} inconnu en style suisse ({', '.join(TYPES)})"); continue
        if "from" not in s:
            e("« from » manquant")
        if s.get("bonhomme") or s.get("persos"):
            e("ni bonhomme ni personnages dans ce style")
        if s.get("fond", "papier") not in FONDS:
            e(f"« fond » : {', '.join(FONDS)}")
        if s.get("source") and s["source"] not in sources:
            e(f"source {s['source']!r} absente de sources")
        n = None
        if k == "barres":
            v = s.get("valeurs"); n = len(v) if isinstance(v, list) else 0
            if not 2 <= n <= 12 or not all(isinstance(x, (int, float)) for x in v) or not any(v):
                e("« valeurs » : 2 à 12 nombres"); continue
            if s.get("titre") is not None and not _textes(s["titre"], 2, 18):
                e("« titre » : 1 ou 2 lignes de 18 signes au plus")
            for c in ("noms", "montre"):
                if s.get(c) and len(s[c]) != n:
                    e(f"autant de « {c} » que de valeurs")
            for x, m in zip(v, s.get("montre") or [], strict=False):
                if _nombre(m) is not None and abs(_nombre(m) - x) > .01:
                    e(f"la barre vaut {x:g} mais affiche « {m} »")
        elif k == "mots":
            n = len(s.get("mots") or [])
            if not _textes(s.get("mots"), 2 if s.get("debout") else 3, 18):
                e("« mots » : 1 à 3 lignes (2 si « debout ») de 18 signes au plus"); continue
        elif k == "chiffre":
            if not 0 < len(str(s.get("valeur", ""))) <= 6 or len(str(s.get("unite", ""))) > 4 or len(str(s.get("note", ""))) > 40:
                e("« valeur » 6 signes au plus, « unite » 4, « note » 40")
        elif k == "carres":
            v, t = _nombre(s.get("vaut", "")), _nombre(s.get("total", ""))
            if not isinstance(s.get("n"), int) or not 2 <= s["n"] <= 120 or v is None:
                e("« n » (2 à 120 carrés) et « vaut » (« 8 € »)")
            elif s.get("total") and (t is None or abs(v * s["n"] - t) > .01):
                e(f"{s['n']} x {s['vaut']} ne fait pas {s['total']}")
        elif k == "tableau":
            n = len(s.get("lignes") or [])
            if not _textes(s.get("lignes"), 6, 28) or n < 2:
                e("« lignes » : 2 à 6 lignes de 28 signes au plus"); continue
            if s.get("valeurs") and len(s["valeurs"]) != n:
                e("autant de « valeurs » que de lignes")
        elif k == "face":
            n = 2
            if any(not isinstance(s.get(c), dict) or not 0 < len(str(s[c].get("valeur", ""))) <= 8 or len(str(s[c].get("nom", ""))) > 34 for c in ("gauche", "droite")):
                e("« gauche » et « droite » : {valeur (8 signes), nom (34)}")
        elif k == "citation":
            t = str(s.get("texte") or "")
            if not t or len(t.split()) > 25 or not s.get("source") or not s.get("source_nom"):
                e("« texte » (phrase exacte, 25 mots au plus), « source » et « source_nom »")
            elif s.get("surligne") and s["surligne"] not in t:
                e("« surligne » doit être un morceau exact de la citation")
        elif k == "objets":
            o = s.get("objets") or []; n = len(o)
            if not 1 <= n <= 3 or any(not isinstance(x, dict) or x.get("objet") not in OBJETS for x in o):
                e(f"« objets » : 1 à 3 parmi {', '.join(OBJETS)}"); continue
            if s.get("titre") is not None and (not _textes(s["titre"], 3, 14) or n > 1 and long):
                e("« titre » : 1 à 3 lignes de 14 signes, avec un seul objet en 16:9")
            for x in o:
                if len(str(x.get("montant", ""))) > 10 or len(str(x.get("nom", ""))) > 22 or len(str(x.get("titre", ""))) > 12:
                    e("objet : « montant » 10 signes, « nom » 22, « titre » 12 au plus")
                if ("de" in x) != ("a" in x):
                    e("objet : « de » et « a » ensemble (le montant défile)")
                li = x.get("lignes") or []
                if len(li) > 5 or any(not isinstance(v, list) or len(v) != 2 for v in li) or x.get("lignes_at") and len(x["lignes_at"]) != len(li):
                    e("ticket : « lignes » [[nom, montant], …] (5 au plus), autant de « lignes_at »"); continue
                som = [_nombre(v[1]) for v in li]
                if x.get("total") and som and None not in som and abs(sum(som) - (_nombre(x["total"]) or 0)) > .01:
                    e(f"ticket : les lignes font {sum(som):.2f}, pas {x['total']}")
        elif k == "preuve":
            t = str(s.get("texte") or "")
            if not t or len(t.split()) > 45 or not s.get("source") or not s.get("source_nom") or not s.get("reference"):
                e("« texte » (mot pour mot, 45 mots au plus, coupes marquées « […] »), « source », « source_nom », « reference » (article, page, date)")
            elif not s.get("surligne") or s["surligne"] not in t:
                e("« surligne » : le morceau exact qui prouve ce que dit la voix")
        elif k == "fin":
            if not 0 < len(str(s.get("next", ""))) <= 60:
                e("« next » (le sujet du prochain épisode, 60 signes au plus)")
            r = s.get("rappel") or []
            if len(r) > 3 or any(not isinstance(x, dict) or not 0 < len(str(x.get("valeur", ""))) <= 6 or len(str(x.get("note", ""))) > 26 for x in r):
                e("« rappel » : 3 au plus, {valeur (6 signes), note (26)}")
        if n is not None and s.get("rouge") is not None and s["rouge"] not in range(n):
            e(f"« rouge » : de 0 à {n - 1}")
        if n is not None and s.get("at") and len(s["at"]) != n:
            e(f"autant de « at » que d'éléments ({n})")
    if scenes[0].get("type") == "fin":
        errs.append("la première scène montre le problème, pas la fin")
    if not any(s.get("type") in ("chiffre", "carres", "face") or s.get("montre") for s in scenes):
        errs.append("au moins une scène qui montre un vrai montant (chiffre, carres, face, ou barres avec « montre »)")
    for a, b in zip(scenes, scenes[1:]):
        if a.get("type") == b.get("type") and (a["type"] != "objets" or [x.get("objet") for x in a.get("objets") or []] == [x.get("objet") for x in b.get("objets") or []]):
            errs.append(f"deux scènes « {a.get('type')} » de suite : change de forme"); break
    if not long and not any(s.get("type") == "objets" for s in scenes):
        errs.append("au moins une scène « objets » : une situation de tous les jours, pas seulement des chiffres")
    return errs + (problemes_long(plan) if long and not plan.get("extrait") else [])


def reperes(x, chemin: str = "") -> list[tuple[str, object]]:
    """Toutes les références de temps d'une scène (`from`, `at`, `…_at`)."""
    out = []
    for k, v in x.items() if isinstance(x, dict) else ():
        if k in ("from", "at") or k.endswith("_at"):
            out += [(chemin + k, r) for r in (v if isinstance(v, list) else [v])]
        elif isinstance(v, dict):
            out += reperes(v, f"{chemin}{k}.")
        elif isinstance(v, list):
            out += [r for x in v if isinstance(x, dict) for r in reperes(x, f"{chemin}{k}.")]
    return out
