"""Shorts tirés d'un épisode long d'« Avant les Frontières » (2 au plus par épisode).

Le réalisateur choisit les passages dans le plan de l'épisode long :
    "shorts": [{"de": "L12", "a": "L20", "accroche": ["IL BRÛLE SON PALAIS", "AVANT L'ENNEMI"],
                "titre": "Pourquoi ce roi a brûlé son propre palais"}, ...]
(35 à 62 s, des phrases entières, qui se comprennent seules). Sans "shorts", l'ouverture de l'épisode sert d'extrait.

Chaque Short est un épisode à part, `episodes/frontieres/shorts/<date>-<slug>-<k>/` (format short, 1080 x 1920) :
  - la VOIX est découpée dans la voix déjà lue de l'épisode long (aucune requête Gemini) ;
  - les plans, étiquettes, tampons, bruitages et cadrages sont repris et recalés sur le passage ; les archives et les
    films sont recopiés depuis l'épisode long ;
  - accroche à l'écran, sous-titres mot à mot, musique de la région, carton final « l'histoire complète sur la chaîne » ;
  - légende : l'accroche, le renvoi vers la vidéo longue, les crédits des archives sous licence CC BY du passage.
Publication : `config/channels/frontieres_shorts.yaml` (dossier Hugging Face à part, publiés un par un après la vidéo longue).

    uv run python -m auracontent.channels.frontieres.cli <épisode long> shorts
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import numpy as np

from . import scenes, timeline as tlmod
from .voice import _read, _write

MAX_SHORTS = 2
MIN_S, MAX_S = 30.0, 62.0
END_TITLE = "L'HISTOIRE COMPLÈTE SUR LA CHAÎNE"
REF_KEYS = ("from", "to", "at", "until", "de", "a")


class Passage:
    """Un passage [phrase a, phrase b] de l'épisode long et la conversion de ses temps vers le Short."""

    def __init__(self, tl, a: int, b: int):
        self.tl, self.a, self.b = tl, a, b
        self.t0 = tl.lines[a][0]
        self.t1 = tl.lines[b][1]

    @property
    def duration(self) -> float:
        return self.t1 - self.t0

    def rel(self, t: float):
        """Temps de la vidéo longue -> référence dans le Short (relative aux phrases : la voix du Short a les mêmes
        durées de phrases, mais d'autres silences)."""
        lines = self.tl.lines
        if t <= self.t0 + 1e-3:
            return 0
        if t >= self.t1 - 1e-3:
            return "end"
        for k in range(self.a, self.b + 1):
            s0, s1, _ = lines[k]
            if s0 <= t <= s1:
                return f"L{k - self.a}@{(t - s0) / max(1e-6, s1 - s0):.3f}"
            nxt = lines[k + 1][0] if k < self.b else self.t1
            if s1 < t < nxt:
                return f"L{k - self.a}.end+{t - s1:.2f}"
        return "end"

    def inside(self, t: float) -> bool:
        return self.t0 - 1e-3 <= t <= self.t1 + 1e-3


def _t(tl, ref):
    try:
        return tl.t(ref)
    except (KeyError, ValueError):
        return None


def choose(plan: dict, tl) -> list[Passage]:
    """Les passages du plan ("shorts"), sinon l'ouverture ; 2 au plus, chacun de 30 à 62 s."""
    out = []
    for sh in (plan.get("shorts") or [])[:MAX_SHORTS]:
        a = int(re.match(r"L(\d+)", str(sh["de"])).group(1)); b = int(re.match(r"L(\d+)", str(sh["a"])).group(1))
        p = Passage(tl, a, min(b, len(tl.lines) - 1))
        p.spec = sh
        out.append(p)
    if not out:                                     # repli : l'ouverture, coupée à la dernière phrase avant ~55 s
        b = 0
        while b + 1 < len(tl.lines) and tl.lines[b + 1][1] - tl.lines[0][0] <= 55:
            b += 1
        p = Passage(tl, 0, b)
        p.spec = {"accroche": plan.get("hook") or [], "titre": plan.get("title", "")}
        out.append(p)
    return out


def problems(plan: dict, tl) -> list[str]:
    """Contrôle des passages choisis (lancé par stills de l'épisode long, via lint)."""
    msgs = []
    if len(plan.get("shorts") or []) > MAX_SHORTS:
        msgs.append(f"{len(plan['shorts'])} Shorts demandés : {MAX_SHORTS} au plus par épisode")
    for i, p in enumerate(choose(plan, tl) if plan.get("shorts") else []):
        if not MIN_S <= p.duration <= MAX_S:
            msgs.append(f"Short {i + 1} ({p.spec.get('de')} → {p.spec.get('a')}) : {p.duration:.0f} s "
                        f"(de {MIN_S:.0f} à {MAX_S:.0f} s)")
        if not p.spec.get("accroche"):
            msgs.append(f"Short {i + 1} : pas d'« accroche » (2 ou 3 lignes à l'écran pendant les 3 premières secondes)")
    return msgs


def _shift_refs(obj: dict, tl, p: Passage) -> dict | None:
    """Recalcule les références de temps d'un élément (plan, étiquette, tampon, bruitage). None : hors du passage."""
    d = dict(obj)
    times = {k: _t(tl, d[k]) for k in REF_KEYS if k in d}
    if not times:
        return d
    lo = min(v for v in times.values() if v is not None) if any(v is not None for v in times.values()) else None
    hi = max(v for v in times.values() if v is not None) if lo is not None else None
    if lo is None or hi < p.t0 or lo > p.t1:
        return None
    for k, v in times.items():
        if v is not None:
            d[k] = p.rel(min(max(v, p.t0), p.t1))
    return d


def build_plan(long_plan: dict, tl, p: Passage, slug: str) -> dict:
    spec = p.spec
    lines = [dict(ln) for ln in long_plan["lines"][p.a:p.b + 1]]
    for ln in lines:
        ln.pop("repere", None); ln.pop("chapitre", None)
    shots = []
    for s in long_plan["shots"]:
        t0, t1 = _t(tl, s["from"]), _t(tl, s["to"])
        if t0 is None or t1 is None or t1 <= p.t0 or t0 >= p.t1:
            continue
        d = dict(s)
        if d.get("type") == "film" and t0 < p.t0:   # film coupé au début du passage : même extrait, lu plus loin
            d["decale"] = round(float(d.get("decale", 0)) + (p.t0 - t0) * float(s.get("speed", 1.0)), 3)
        d["from"], d["to"] = p.rel(max(t0, p.t0)), p.rel(min(t1, p.t1))
        if "pins" in d:
            d["pins"] = [dict(pin, at=p.rel(min(max(_t(tl, pin["at"]) or p.t0, p.t0), p.t1))) for pin in d["pins"]
                         if "at" not in pin or _t(tl, pin["at"]) is not None]
        if d.get("route"):
            d["route"] = {k: (p.rel(min(max(_t(tl, v) or p.t0, p.t0), p.t1)) if k in ("at", "until") else v)
                          for k, v in d["route"].items()}
        d.pop("transition", None)
        shots.append(d)
    if not shots:
        raise ValueError("aucun plan dans ce passage")
    shots[0]["from"] = 0
    if shots[0].get("type", "image") == "image":    # pas de relief imposé au 1er plan (il venait du milieu du film)
        shots[0]["fx"] = {**shots[0].get("fx", {}), "depth": shots[0].get("fx", {}).get("depth", 0)}
    shots[-1]["to"] = "end"
    shots.append({"type": "fog", "from": "end", "to": "fin"})   # fond propre sous le carton final
    for a_, b_ in zip(shots, shots[1:]):            # pas de trou entre deux plans recalés
        b_["from"] = a_["to"]
    hook_end = 3.0 + 0.4                            # rien d'autre à l'écran pendant l'accroche

    def keep(items):
        out = []
        for o in items:
            x = _shift_refs(o, tl, p)
            if x is None:
                continue
            x.pop("y", None)                        # positions du format long : celles du Short par défaut
            out.append(x)
        return out

    def first_line_time(ref) -> float:
        """Temps approché d'une référence du Short (pour savoir si elle tombe pendant l'accroche)."""
        if ref in (0, "0"):
            return 0.0
        m = re.match(r"L(\d+)(?:@([\d.]+)|\.end\+([\d.]+))?$", str(ref))
        if not m:
            return 99.0
        k = int(m.group(1)); s0, s1, _ = tl.lines[p.a + k]
        base = s0 - p.t0 + tlmod.LEAD_IN
        if m.group(2):
            return base + float(m.group(2)) * (s1 - s0)
        if m.group(3):
            return s1 - p.t0 + tlmod.LEAD_IN + float(m.group(3))
        return base

    def after_hook(items, start_key):
        for x in items:
            if first_line_time(x.get(start_key, 0)) < hook_end:
                x[start_key] = hook_end
        return [x for x in items if not isinstance(x.get("to", x.get("until")), (int, float)) or True]
    music = long_plan.get("music") or {}
    mode = "mineur"
    for sec in music.get("sections", []):
        st, en = _t(tl, sec[0]), _t(tl, sec[1])
        if st is not None and en is not None and st <= (p.t0 + p.t1) / 2 <= en:
            mode = sec[2]
    hits = [[p.rel(h), a] for h, a in ((_t(tl, x[0]), x[1]) for x in music.get("hits", [])) if h is not None and p.inside(h)]
    used = sorted(({s.get("image") for s in shots} | {s.get("background") for s in shots}
                   | {(s.get("top") or {}).get("image") for s in shots} | {(s.get("bottom") or {}).get("image") for s in shots}
                   | {k for s in shots for k in scenes.images_de(s)}) - {None})
    plan = {
        "slug": slug, "format": "short", "extrait_de": long_plan.get("slug") or "", "titre_long": long_plan.get("title", ""),
        "title": (spec.get("titre") or long_plan.get("title", ""))[:100],
        "hook": [x.upper() for x in spec.get("accroche", [])][:3], "hook_seconds": 3.0,
        "header": long_plan.get("header", ""), "end_title": END_TITLE, "end_sub": [],
        "grade": long_plan.get("grade", "clair"), "voice": long_plan.get("voice", {}),
        "images": {k: v for k, v in (long_plan.get("images") or {}).items() if k in used},
        "films": {k: v for k, v in (long_plan.get("films") or {}).items() if any(s.get("film") == k for s in shots)},
        "lines": lines, "shots": shots,
        "labels": after_hook(keep(long_plan.get("labels", [])), "from"),
        "stamps": after_hook(keep(long_plan.get("stamps", [])), "at"),
        "flash": [p.rel(t) for t in (_t(tl, f) for f in long_plan.get("flash", [])) if t is not None and p.inside(t)],
        "bruitages": keep(long_plan.get("bruitages", [])),
        "music": {"region": (music.get("region") or None), "tonique": music.get("tonique"),
                  "sections": [[0, "fin", mode, 3.8, 2]], "hits": hits},
        "sources": long_plan.get("sources", []),
    }
    plan["music"] = {k: v for k, v in plan["music"].items() if v is not None}
    if not plan["music"].get("region"):
        from .palettes import infer_region
        plan["music"]["region"] = infer_region(long_plan)   # même couleur sonore que l'épisode long
    return plan


def caption(plan: dict, credits: dict, long_caption: str) -> str:
    from .description import credits_line
    used = {k: v for k, v in credits.items() if k in plan.get("images", {}) or k.removeprefix("film:") in plan.get("films", {})}
    tags = " ".join(dict.fromkeys(re.findall(r"#\w+", long_caption) + ["#shorts"]))
    return "\n\n".join(x for x in [
        plan["title"],
        f"▶ L'histoire complète : « {plan.get('titre_long', '')} », sur la chaîne.",
        credits_line(used), tags] if x)


def make(episode: Path) -> list[Path]:
    """Écrit les Shorts d'un épisode long (voix, minutage, plan, archives) ; renvoie leurs dossiers."""
    long_plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    tl = tlmod.load(episode)
    timing = json.loads((episode / "voice" / "timing.json").read_text(encoding="utf-8"))
    voice = _read(episode / "voice" / "voice.wav")
    from .voice import SR
    root = episode.parent.parent / "shorts"
    base = (long_plan.get("slug") or episode.name)
    credits_f = episode / "img" / "credits.json"
    credits = json.loads(credits_f.read_text(encoding="utf-8")) if credits_f.exists() else {}
    out = []
    for k, p in enumerate(choose(long_plan, tl), 1):
        if not MIN_S - 5 <= p.duration <= MAX_S + 5:
            print(f"   ⚠️ Short {k} : passage de {p.duration:.0f} s, ignoré (de {MIN_S:.0f} à {MAX_S:.0f} s)")
            continue
        d = root / f"{episode.name}-short-{k}"
        if (d / "publication.json").exists():       # déjà déposé : jamais refait ni redéposé (doublon en file)
            print(f"   Short {k} : déjà déposé ({d.name}), gardé tel quel")
            continue
        if d.exists():
            shutil.rmtree(d)
        (d / "voice").mkdir(parents=True)
        slug = f"{base}-short-{k}"
        plan = build_plan(long_plan, tl, p, slug)
        # voix : découpée dans la voix lue de l'épisode long (temps de timing.json, sans l'amorce LEAD_IN)
        lt = timing["lines"]
        a = max(0.0, lt[p.a]["t0"] - 0.05); b = min(len(voice) / SR, lt[p.b]["t1"] + 0.3)
        seg = voice[int(a * SR):int(b * SR)].copy()
        f = int(0.02 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
        _write(d / "voice" / "voice.wav", seg)
        (d / "voice" / "timing.json").write_text(json.dumps({"duration": round(b - a, 3), "lines": [
            {"t0": round(x["t0"] - a, 3), "t1": round(x["t1"] - a, 3), "text": x["text"]} for x in lt[p.a:p.b + 1]]},
            ensure_ascii=False, indent=1), encoding="utf-8")
        (d / "voice" / "moteur.json").write_text(json.dumps({"moteur": "extrait", "de": episode.name}), encoding="utf-8")
        # archives et films de l'épisode long
        (d / "img").mkdir()
        for key in plan["images"]:
            for src in (episode / "img").glob(f"{key}.*"):
                shutil.copy2(src, d / "img" / src.name)
        (d / "img" / "credits.json").write_text(json.dumps(
            {k: v for k, v in credits.items() if k in plan["images"] or k.removeprefix("film:") in plan["films"]},
            ensure_ascii=False, indent=1), encoding="utf-8")
        if plan["films"]:
            (d / "film").mkdir()
            for src in (episode / "film").glob("*.mp4"):
                shutil.copy2(src, d / "film" / src.name)
        plan["caption"] = caption(plan, credits, long_plan.get("caption", ""))
        (d / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"   Short {k} : {d.name} ({p.duration:.0f} s, phrases {p.a} à {p.b})")
        out.append(d)
    return out
