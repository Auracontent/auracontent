"""Images du format « expliqué par un bonhomme » : chaque image est calculée à partir du temps (rendu parallèle,
planche à n'importe quel instant). Deux formats pour le même plan :

  vertical (1080 x 1920, Shorts) : zone sûre x 60-930, y 200-1440 (interface YouTube/TikTok au-delà)
    215-415   titre écrit à la main (2 lignes) + titre2 (jaune)
    440-950   accessoires (cadre virtuel 1000 x 560)
    915-1435  le bonhomme (pieds à y = 1435)
  paysage (1920 x 1080, vidéos longues)
    40-215    titre + titre2
    230-1010  accessoires à droite ; bonhomme à gauche (pieds à y = 1045)
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from . import draw as D

if TYPE_CHECKING:
    from pathlib import Path

    from auracontent.channels.finance.timeline import Timeline

NNBSP = "\u202f"          # espace fine insécable entre les milliers

LAYOUTS = {
    "vertical": {
        "size": (1080, 1920), "props": (60, 430, 930, 905), "fig_y": 1500, "fig_s": 1.12,
        "fig_x": {"gauche": 300, "centre": 495, "droite": 690}, "fig_default": "centre",
        "title_y": 278, "title_size": 86, "title_w": 860, "title_lines": 2, "title2_y": 418, "title2_size": 64,
        "hook_size": 150, "hook_y": 330, "focus": (495, 800), "look": 0.0,
        "cap_y": 1000, "cap_x": 495, "cap_size": 92, "cap_w": 860, "fig_s_cap": 0.8,
    },
    "paysage": {
        "size": (1920, 1080), "props": (820, 230, 1870, 1010), "fig_y": 1045, "fig_s": 1.31,
        "fig_x": {"gauche": 400, "centre": 400, "droite": 400}, "fig_default": "gauche",
        "title_y": 100, "title_size": 80, "title_w": 1780, "title_lines": 1, "title2_y": 188, "title2_size": 64,
        "hook_size": 170, "hook_y": 150, "focus": (960, 520), "look": 0.7,
        "cap_y": 1000, "cap_x": 1345, "cap_size": 80, "cap_w": 1000, "fig_s_cap": 1.31,
    },
}
DISCLAIMER = "Contenu pédagogique, pas un conseil en investissement."
BRAND = ("LE FRIC", "EN CLAIR")
TAGLINE = "L'argent, sans langue de bois."
DEFAULT_POSE = {"accroche": ("choc", "tete"), "compteur": ("content", "bas"), "notifications": ("stresse", "bas"),
                "choix": ("pense", "menton"), "repartition": ("content", "montre"), "liste": ("content", "montre"),
                "fin": ("malin", "piece"), "objets": ("pense", "bas")}


class Renderer:
    def __init__(self, episode: Path, tl: Timeline):
        self.ep, self.tl = episode, tl
        self.fmt = tl.plan.get("format", "vertical")
        self.L = LAYOUTS[self.fmt]
        self.W, self.H = self.L["size"]
        self.box = D.Box(self.L["props"])
        self.theme = tl.plan.get("theme", "noir")
        # sous-titres mot à mot (1 à 3 mots, au rythme de la voix), sous l'image : le bonhomme rapetisse pour leur
        # laisser la place
        self.captions = bool(tl.plan.get("sous_titres"))
        if self.captions and self.fmt == "vertical":        # scène plus grande, sous-titres juste dessous
            self.box = D.Box((20, 400, 1060, 1000))
            self.L = {**self.L, "cap_y": 1075}
        if self.captions:
            from auracontent.channels.finance.timeline import caption_chunks
            self.chunks = caption_chunks(tl.words, max_words=3, max_chars=22)
        self.scenes = []
        raw = tl.plan["scenes"]
        for i, sc in enumerate(raw):
            t0 = tl.t(sc["from"])
            t1 = tl.t(raw[i + 1]["from"]) if i + 1 < len(raw) else tl.dur
            self.scenes.append({**sc, "t0": t0, "t1": t1})

    # ---------- temps ----------
    def at(self, sc: dict, ref, default: float) -> float:
        return self.tl.t(ref) if ref is not None else sc["t0"] + default

    def scene_at(self, t: float) -> dict:
        cur = self.scenes[0]
        for sc in self.scenes:
            if sc["t0"] <= t + 1e-6:
                cur = sc
        return cur

    # ---------- image ----------
    def frame(self, fi: int) -> np.ndarray:
        t = fi / 30.0
        sc = self.scene_at(t)
        pen = D.Pen(self.W, self.H, self.theme)
        pen.t = t
        u = t - sc["t0"]
        if sc["type"] == "accroche":
            hx, hy = self.W / 2, self.L["hook_y"] + 40
            D.rays(pen, hx, hy, (0.55 + 0.45 * D.ease(u / 0.35)) * (1 - 0.35 * D.ease((u - 1.2) / 1.0)), rot=t * 0.25,
                   r1=self.W * 0.9)
        if sc.get("pluie"):
            D.rain(pen, t)
        getattr(self, "_" + sc["type"])(pen, sc, t, u)
        self._titles(pen, sc, t)
        self._figure(pen, sc, t)
        self._persos(pen, sc, t)
        if sc["type"] == "objets":
            self._objets(pen, sc, t, u, front=True)            # ce qui passe devant le bonhomme (bureau)
        z, dx, dy = self.camera(sc, t)
        fx, fy = self.L["focus"]
        im = pen.image(z, fx, fy, dx, dy)
        if self.captions and sc["type"] != "fin":
            self._caption(im, t)
        return np.asarray(im)

    # ---------- sous-titres mot à mot (posés après la caméra : ils ne tremblent pas) ----------
    def _caption(self, im, t: float):
        cur = self.chunks[0] if self.chunks and t < self.chunks[0][0] else None   # 1re image : déjà des mots
        for c in self.chunks:
            if c[0] <= t < c[1]:
                cur = c
        if not cur:
            return
        from PIL import ImageDraw
        txt = " ".join(w for _a, _b, w in cur[2]).replace("\u202f", " ")
        L = self.L
        size, lines = D.fit(txt, L["cap_size"], L["cap_w"], 2, "petit", min_size=40)
        k = 1 + 0.12 * (1 - D.ease(max(0.0, t - cur[0]) / 0.12))          # petit « pop » à chaque groupe de mots
        f = D.font(size * k / D.SS, "petit")
        ink = D.INK if self.theme == "blanc" else D.WHITE
        halo = D.PAPER if self.theme == "blanc" else D.BLACK
        d = ImageDraw.Draw(im)
        lh = size * 1.05
        y0 = L["cap_y"] - lh * (len(lines) - 1) / 2
        for i, ln in enumerate(lines):
            d.text((L["cap_x"], y0 + i * lh), ln, font=f, fill=ink, anchor="mm", stroke_width=7, stroke_fill=halo)

    # ---------- caméra : coup de zoom à chaque scène, sur les chocs, et tremblement ----------
    def camera(self, sc: dict, t: float) -> tuple[float, float, float]:
        u = t - sc["t0"]
        dur = max(0.5, sc["t1"] - sc["t0"])
        hook = sc["type"] == "accroche"
        z = 1.0 + 0.03 * D.clamp(u / dur)                                  # lente poussée, l'image vit
        punch = 0.20 if hook else 0.07
        z += punch * (1 - D.ease(u / (0.32 if hook else 0.3)))            # arrive « dans la figure »
        shake = 18 * max(0.0, 1 - u / 0.45) if hook else 0.0
        hits = [self.tl.t(r["at"]) for r in (sc.get("bonhomme") or {}).get("reactions", [])
                if r.get("hop") or r.get("zoom") or r.get("expr") in ("choc", "colere")]
        if hook and sc.get("chiffre"):
            hits.append(self.at(sc, sc.get("chiffre_at"), 0.9))
        for ha in hits:
            if 0 <= t - ha < 0.35:
                k = 1 - (t - ha) / 0.35
                z += 0.06 * k
                shake = max(shake, 12 * k)
        dx = shake * math.sin(t * 91.0)
        dy = shake * math.cos(t * 77.0)
        return z, dx, dy

    def _titles(self, pen: D.Pen, sc: dict, t: float):
        L = self.L
        hook = sc["type"] == "accroche"
        if hook and sc.get("title"):
            self._hook_title(pen, sc, t)
        elif sc.get("title"):
            t0 = self.at(sc, sc.get("title_at"), 0.0)
            size0 = L["hook_size"] if hook else L["title_size"]
            col = D.color(sc.get("title_color"), D.RED if hook else D.WHITE)
            size, lines = D.fit(sc["title"], size0, L["title_w"], L["title_lines"] if not hook else 2)
            y = L["title_y"] + ((30 if self.fmt == "vertical" else 40) if hook else 0)
            pen.block(self.W / 2, y, lines, size, col, reveal=(t - t0) / 0.45)
        if sc.get("title2"):
            t0 = self.at(sc, sc.get("title2_at"), 1.5)
            size, lines = D.fit(sc["title2"], L["title2_size"], L["title_w"], 1)
            y = L["title2_y"] + (40 if hook and self.fmt == "vertical" else 0)
            pen.block(self.W / 2, y, lines, size, D.color(sc.get("title2_color"), D.YELLOW), reveal=(t - t0) / 0.45)

    def _hook_title(self, pen: D.Pen, sc: dict, t: float):
        """Accroche au lettrage du logo : MAJUSCULES, blanc puis or, visible dès l'image 0 (pas d'écriture lente)."""
        L = self.L
        size, lines = D.fit(sc["title"].upper(), L["hook_size"], L["title_w"], 2, "titre", min_size=60)
        lh = size * 1.02
        y0 = L["hook_y"] - lh * (len(lines) - 1) / 2
        last = D.color(sc.get("title_color"), D.GOLD)
        for i, ln in enumerate(lines):
            col = last if i == len(lines) - 1 else D.WHITE
            st = {"stroke": 5, "stroke_col": D.OUTLINE} if self.theme == "blanc" and col == D.GOLD else {}
            pen.text(self.W / 2, y0 + i * lh, ln, size, col, "titre", **st)
        w = D.font(size, "titre").getlength(lines[-1]) / D.SS
        D.swoosh(pen, self.W / 2 - w / 2, self.W / 2 + w / 2, y0 + (len(lines) - 1) * lh + size * 0.62,
                 D.ease((t - sc["t0"] - 0.25) / 0.35), D.RED, size * 0.09)

    def _figure(self, pen: D.Pen, sc: dict, t: float):
        bh = sc.get("bonhomme") or {}
        if bh.get("cache"):
            return
        expr, arms = DEFAULT_POSE.get(sc["type"], ("neutre", "bas"))
        expr, arms = bh.get("expr", expr), bh.get("arms", arms)
        hop = 0.0
        for r in sorted(bh.get("reactions", []), key=lambda r: self.tl.t(r["at"])):
            ra = self.tl.t(r["at"])
            if ra <= t:
                expr, arms = r.get("expr", expr), r.get("arms", arms)
                if r.get("hop") and t - ra < 0.9:
                    hop = abs(math.sin((t - ra) * 7)) * 45 * (1 - (t - ra) / 0.9)
        L = self.L
        if self._side(sc):                                       # dans la scène, à gauche, au niveau des objets
            x, y = self.box.p(*bh.get("at_xy", (175, 560)))
            D.figure(pen, x, y, float(bh.get("taille", 0.66)), expr, arms, t, hop=hop, look=0.7)
            return
        pos = bh.get("pos", L["fig_default"])
        fs = L["fig_s_cap"] if self.captions else L["fig_s"]
        D.figure(pen, L["fig_x"].get(pos, L["fig_x"][L["fig_default"]]), L["fig_y"], fs, expr, arms, t,
                 hop=hop, look=L["look"])

    def _persos(self, pen: D.Pen, sc: dict, t: float):
        """Le casting : d'autres personnages entrent selon ce que dit la voix (banquier, patron, vendeuse...)."""
        b = self.box
        for p in sc.get("persos") or []:
            a0 = self.at(sc, p.get("at"), 0.0)
            if t < a0:
                continue
            expr, arms, hop, bub = p.get("expr", "neutre"), p.get("arms", "bas"), 0.0, p.get("bulle")
            bub_t = self.at(sc, p.get("bulle_at"), a0 - sc["t0"] + 0.3) if bub else 0
            for r in sorted(p.get("reactions", []), key=lambda r: self.tl.t(r["at"])):
                ra = self.tl.t(r["at"])
                if ra <= t:
                    expr, arms = r.get("expr", expr), r.get("arms", arms)
                    if r.get("bulle"):
                        bub, bub_t = r["bulle"], ra
                    if r.get("hop") and t - ra < 0.9:
                        hop = abs(math.sin((t - ra) * 7)) * 45 * (1 - (t - ra) / 0.9)
            vx, vy = p.get("pos", (175, 560))
            x, y = b.p(vx, vy)
            k = 1.0 if a0 <= sc["t0"] + 0.01 else D.back((t - a0) / 0.3)
            sz = float(p.get("taille", 0.62)) * max(0.05, k)
            flip = bool(p.get("flip", vx > 600))
            hx, hy, hr = D.figure(pen, x, y, sz, expr, arms, t, hop=hop, look=-0.7 if flip else 0.7, flip=flip,
                                  tenue=D.CASTING.get(p["perso"], {}))
            if bub:
                D.bulle(pen, hx, hy, hr, bub, (t - bub_t) / 0.3, -1 if flip else 1)

    def _side(self, sc: dict) -> bool:
        """Scène « objets » avec sous-titres et bonhomme visible : il joue dans l'image, à gauche (comme un acteur)."""
        return sc["type"] == "objets" and self.captions and not (sc.get("bonhomme") or {}).get("cache") \
            and self.fmt == "vertical"

    # ---------- scènes (coordonnées virtuelles 1000 x 560) ----------
    def _accroche(self, pen, sc, t, u):
        b = self.box
        if sc.get("chiffre"):
            c0 = self.at(sc, sc.get("chiffre_at"), 0.9)
            k = D.clamp((t - c0) / 0.18)
            if t >= c0:
                size, lines = D.fit(sc["chiffre"], b.s(200), b.s(980), 1, "titre", min_size=20)
                size *= 1 + 0.5 * (1 - D.ease(k))
                pen.text(*b.p(500, 200), lines[0], size, D.color(sc.get("chiffre_color"), D.GOLD), "titre")
        if sc.get("carte"):
            D.bank_card(pen, b, 500, 200, sc["carte"], D.back((t - self.at(sc, sc.get("carte_at"), 1.2)) / 0.5))
        if sc.get("sous_titre"):
            t0 = self.at(sc, sc.get("sous_titre_at"), 2.5)
            size, lines = D.fit(sc["sous_titre"], b.s(66), b.s(980), 1, min_size=20)
            pen.block(*b.p(500, 445), lines, size, D.YELLOW, reveal=(t - t0) / 0.5)

    def _compteur(self, pen, sc, t, u):
        b = self.box
        c0 = self.at(sc, sc.get("count_at"), 0.4)
        k = D.ease((t - c0) / float(sc.get("count_seconds", 1.8)))
        start, end = float(sc.get("start", 0)), float(sc["value"])
        val = start + (end - start) * k
        dec = int(sc.get("decimals", 0))
        num = f"{val:,.{dec}f}".replace(",", NNBSP).replace(".", ",")
        txt = sc.get("format", "{n} €").replace("{n}", num)
        col = D.color(sc.get("color"), D.GOLD if end >= start else D.RED)
        size, lines = D.fit(txt, b.s(170), b.s(960), 1, "titre")
        pen.text(*b.p(500, 115), lines[0], size, col, "titre")
        if sc.get("legende"):
            size, lines = D.fit(sc["legende"], b.s(46), b.s(960), 1, min_size=10)
            pen.text(*b.p(500, 215), lines[0], size, D.WHITE, reveal=(t - c0) / 0.8)
        if sc.get("pieces") == "pile":
            D.coin_pile(pen, b, 500, 500, 14, k)
        elif sc.get("pieces") == "fuite":
            self._leak(pen, t, c0, 8, (420, 360))

    def _leak(self, pen, t, t0, n, origin):
        b = self.box
        for i in range(n):
            k = t - t0 - i * 0.45
            if 0 < k < 1.3:
                D.coin(pen, b, origin[0] + k * 700, origin[1] - math.sin(k * 2.4) * 300, 28)

    def _notifications(self, pen, sc, t, u):
        b = self.box
        items = sc["items"]
        ats = [self.tl.t(a) for a in sc["at"]] if sc.get("at") else [sc["t0"] + 0.6 + 0.7 * i for i in range(len(items))]
        cx = 680 if sc.get("compteur") else 500
        D.phone(pen, b, cx, 300, 500)
        step = min(86, 400 / max(1, len(items)))
        for i, (it, a) in enumerate(zip(items, ats, strict=True)):
            D.notif(pen, b, cx, 130 + i * step, it, (t - a) / 0.35, 236)
        cp = sc.get("compteur")
        if cp:
            start, end = float(cp.get("start", 0)), float(cp["value"])
            k = D.ease((t - ats[0]) / max(0.5, ats[-1] - ats[0] + 0.5))
            val = start + (end - start) * k
            txt = cp.get("format", "{n} €").replace("{n}", f"{round(val):,}".replace(",", NNBSP))
            col = D.RED if end < start and k > 0.6 else D.WHITE
            size, lines = D.fit(txt, b.s(120), b.s(420), 1, "titre")
            pen.text(*b.p(230, 200), lines[0], size, col, "titre")
            if cp.get("fuite", True):
                self._leak(pen, t, ats[0] + 0.2, len(items) + 3, (230, 300))

    def _choix(self, pen, sc, t, u):
        b = self.box
        brain = sc.get("cerveau", True)
        if brain:
            D.brain_bubble(pen, b, 170, 250, D.back((t - sc["t0"] - 0.3) / 0.6))
        xs = (510, 830) if brain else (270, 730)
        bw, bh = (290, 220) if brain else (420, 270)
        for side, x, a_def, col_def in (("left", xs[0], 1.0, "vert"), ("right", xs[1], 2.4, "gris")):
            o = sc[side]
            a = D.back((t - self.at(sc, o.get("at"), a_def)) / 0.5)
            D.value_box(pen, b, x, 260, bw, bh, o.get("label", ""), o.get("value", ""), D.color(o.get("couleur"), D.color(col_def)), a)
        if "pick" in sc:
            p0 = self.at(sc, sc.get("pick_at"), 4.0)
            k = D.ease((t - p0) / 0.6)
            x = xs[int(sc["pick"])]
            if brain and int(sc["pick"]) == 0:
                D.arrow(pen, b, 330, 260, 360, 260, k, D.RED)
            pen.arc(*b.p(x, 260), b.s(175 if brain else 240), 0, 360 * k, D.RED, b.s(9))
            if sc.get("pick_label"):
                size, lines = D.fit(sc["pick_label"], b.s(54), b.s(600), 1, min_size=10)
                pen.text(*b.p(x, 485 if brain else 540), lines[0], size, D.RED, reveal=(t - p0 - 0.6) / 0.8)

    def _repartition(self, pen, sc, t, u):
        b = self.box
        src = sc.get("source_label", "salaire")
        x0, y0 = b.p(40, 225)
        x1, y1 = b.p(270, 335)
        pen.rect(x0, y0, x1, y1, out=D.GOLD, w=b.s(7), rad=b.s(18))
        size, lines = D.fit(src, b.s(58), b.s(200), 1, min_size=10)
        pen.text(*b.p(155, 280), lines[0], size, D.GOLD)
        parts = sc["parts"]
        ys = {1: [280], 2: [130, 430], 3: [70, 280, 490]}[len(parts)]
        for i, (p, y) in enumerate(zip(parts, ys, strict=True)):
            a0 = self.at(sc, p.get("at"), 0.8 + 1.4 * i)
            col = D.color(p.get("couleur"), D.GREEN if i == 0 else D.GREY)
            k = D.ease((t - a0) / 0.7)
            D.arrow(pen, b, 285, 280, 470, y, k, col)
            if k > 0.9:
                if p.get("bocal"):
                    D.jar(pen, b, 570, y + 10, D.ease((t - a0 - 0.7) / 1.4) * float(p.get("fill", 0.7)), col, 0.55)
                size, lines = D.fit(p["label"], b.s(50), b.s(330), 2, min_size=10)
                pen.block(*b.p(830, y), lines, size, col if p.get("bocal") else D.WHITE, reveal=(t - a0 - 0.7) / 0.6)

    def _liste(self, pen, sc, t, u):
        b = self.box
        items = sc["items"]
        ats = [self.tl.t(a) for a in sc["at"]] if sc.get("at") else [sc["t0"] + 0.5 + 1.2 * i for i in range(len(items))]
        ys = {1: [280], 2: [160, 400], 3: [90, 280, 470]}[len(items)]
        for i, (it, a, y) in enumerate(zip(items, ats, ys, strict=True)):
            k = D.back((t - a) / 0.45)
            if k <= 0:
                continue
            x0, y0 = b.p(500 - 470 * k, y - 80)
            x1, y1 = b.p(500 + 470 * k, y + 80)
            pen.rect(x0, y0, x1, y1, out=D.WHITE, w=b.s(6), rad=b.s(24))
            if k > 0.8:
                pen.circ(*b.p(90, y), b.s(42), fill=D.YELLOW)
                pen.text(*b.p(90, y), str(i + 1), b.s(54), D.BLACK)
                size, lines = D.fit(it, b.s(48), b.s(780), 2, min_size=10)
                pen.block(*b.p(555, y), lines, size, D.WHITE)

    # positions par défaut (cadre 1000 x 560) selon le nombre d'objets ; les flèches occupent le centre
    SLOTS = {1: [(500, 280)], 2: [(240, 280), (760, 280)], 3: [(190, 130), (810, 130), (500, 420)],
             4: [(185, 120), (815, 120), (185, 430), (815, 430)],
             5: [(185, 120), (815, 120), (185, 430), (815, 430), (500, 60)],
             6: [(170, 130), (500, 130), (830, 130), (170, 430), (500, 430), (830, 430)]}

    def _objets(self, pen, sc, t, u, front=False):
        b = self.box
        side = self._side(sc)
        items = [it for it in (sc.get("items") or []) if bool(it.get("devant")) == front]
        n = len(items)
        fl = None if front else sc.get("fleches")
        slots = self.SLOTS.get(n, self.SLOTS[6])
        size_def = {1: 440, 2: 400}.get(n, 330)
        if side:                                   # le bonhomme prend la gauche : objets resserrés à droite
            slots = [(370 + x * 0.63, y) for x, y in slots]
            size_def = int(size_def * 0.8)
        if not front and sc.get("citation"):
            c = sc["citation"]
            c0 = self.at(sc, c.get("at"), 0.2)
            h0 = self.at(sc, c.get("surligne_at"), 1.0)
            D.citation(pen, b, c["texte"], c.get("surligne", ""), c.get("source", ""), (t - c0) / 0.35,
                       (t - h0) / float(c.get("surligne_seconds", 1.2)), float(c.get("y", 40)))
        for i, it in enumerate(items):
            x, y = it.get("pos") or slots[min(i, len(slots) - 1)]
            a0 = self.at(sc, it.get("at"), 0.3 + 0.5 * i)
            k = 1.0 if a0 <= 0.01 else D.clamp((t - a0) / 0.4)    # objet posé à 0 : visible dès l'image 0
            bob = math.sin(t * 2.2 + i) * 4                       # l'objet respire un peu
            yeux = it.get("yeux")
            for r in it.get("reactions", []):                     # l'objet change de tête sur un mot
                if self.tl.t(r["at"]) <= t:
                    yeux = r.get("yeux", yeux)
            tx0 = self.at(sc, it.get("texte_at"), 0.0) if it.get("texte_at") is not None else a0 + 0.4
            D.objet(pen, b, it["objet"], x, y + (0 if it.get("devant") else bob), float(it.get("taille", size_def)), k,
                    "€€€" if it.get("prix") is True else it.get("prix"), yeux, it.get("texte"), (t - tx0) / 0.5)
            if it.get("label") and k >= 1:
                size, lines = D.fit(it["label"], b.s(80), b.s(340), 1, "titre", min_size=10)
                pen.text(*b.p(x, y + float(it.get("taille", size_def)) * 0.6), lines[0], size, D.WHITE, "petit",
                         reveal=(t - a0 - 0.4) / 0.4)
        if fl:
            a0 = self.at(sc, fl.get("at"), 0.5)
            k = 1.0 if a0 <= 0.01 else D.clamp((t - a0) / 1.0)
            cx, base = fl.get("pos", (680 if side else 500, 470 if n != 1 else 520))
            D.fleches(pen, b, cx, base, k, int(fl.get("n", 5)), fl.get("sens", "haut"),
                      D.color(fl.get("couleur"), D.RED), float(fl.get("hauteur", 340)))
        if sc.get("chiffre"):
            c0 = self.at(sc, sc.get("chiffre_at"), 0.6)
            if t >= c0:
                kk = D.clamp((t - c0) / 0.18)
                size, lines = D.fit(sc["chiffre"], b.s(190), b.s(600), 1, "titre", min_size=20)
                size *= 1 + 0.4 * (1 - D.ease(kk))
                st = {"stroke": 5, "stroke_col": D.OUTLINE} if self.theme == "blanc" else {}
                pen.text(*b.p(*sc.get("chiffre_pos", (500, 280))), lines[0], size,
                         D.color(sc.get("chiffre_color"), D.RED), "titre", **st)

    def _fin(self, pen, sc, t, u):
        b = self.box
        # le logo en lettres : LE FRIC (blanc) EN CLAIR (or)
        f = D.font(b.s(110), "titre")
        w1, w2 = (f.getlength(x + " ") / D.SS for x in BRAND)
        x0 = b.p(500, 0)[0] - (w1 + w2) / 2
        y = b.p(0, 75)[1]
        k = D.back(u / 0.35)
        if k > 0:
            sz = b.s(110) * k
            pen.text(x0 + w1 / 2, y, BRAND[0], sz, D.WHITE, "titre")
            pen.text(x0 + w1 + w2 / 2, y, BRAND[1], sz, D.GOLD, "titre")
        pen.text(*b.p(500, 165), TAGLINE, b.s(46), D.WHITE, reveal=(u - 0.3) / 0.5)
        pen.text(*b.p(500, 265), sc.get("kicker", "la suite :"), b.s(56), D.GREY, reveal=(u - 0.6) / 0.3)
        size, lines = D.fit(sc["next"], b.s(80), b.s(960), 2)
        pen.block(*b.p(500, 375), lines, size, D.YELLOW, reveal=(u - 0.8) / 0.6)
        pen.text(*b.p(500, 525), DISCLAIMER, b.s(28), D.GREY, "petit")


def stills_times(r: Renderer) -> list[float]:
    ts = [0.4, 1.5]
    for s in r.scenes:
        ts += [s["t0"] + min(2.5, (s["t1"] - s["t0"]) * 0.5), s["t1"] - 0.15]
    return sorted({round(min(r.tl.dur - 0.05, max(0.0, x)), 2) for x in ts})
