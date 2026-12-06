"""plan.json d'un documentaire : chapitres, phrases, plans ; ligne de temps après l'étape voix.

plan.json :
  {"slug", "title", "series", "voice": {"name", "style", "pause"},
   "images": {"<clé>": "File:Nom.jpg", ...},
   "chapters": [{"title": "Le faux docteur",            # pas de carton pour le chapitre 0 (accroche)
                 "lines": [{"text": "...", "image": "<clé>", "cam": [[u, cx, cy, h], ...],
                            "label": "RICHFORD, NEW YORK", "big": "50 $", "pause": 0.6, "depth": 0.8}]}]}

  image : archive du plan ; absente = le plan précédent continue (même image, caméra continue sur plusieurs phrases).
  cam   : images clés de la caméra (u 0..1 dans le plan ; cx, cy centre 0..1 ; h hauteur du cadre 0..1 de l'image).
          Par défaut, une lente avancée vers le centre.
  label : nom ou lieu en or, en bas à gauche, pendant la phrase.  big : chiffre clé en or, au centre, pendant la phrase.

voice/timing.json (écrit par documentaire.voice) :
  {"duration", "lines": [{"t0", "t1", "text", "chapter"}], "cards": [{"t0", "t1", "kind": "title" | "chapter", "chapter"}]}
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

FPS = 30
W, H = 1920, 1080
LEAD_IN = 0.4          # silence avant la première phrase
TITLE_SECONDS = 4.0    # carton du titre, après l'accroche (chapitre 0)
CARD_SECONDS = 3.0     # carton de chaque chapitre suivant
END_SECONDS = 3.0      # image finale après la dernière phrase
CROSSFADE = 0.5        # fondu entre deux plans


def read_plan(episode: Path) -> dict:
    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    if not plan.get("chapters"):
        raise ValueError("plan.json : aucun chapitre")
    for ci, ch in enumerate(plan["chapters"]):
        if not ch.get("lines"):
            raise ValueError(f"plan.json : chapitre {ci} sans phrase")
        if ci and not ch.get("title"):
            raise ValueError(f"plan.json : chapitre {ci} sans titre (carton)")
    if not plan["chapters"][0]["lines"][0].get("image"):
        raise ValueError("plan.json : la première phrase doit avoir une image")
    return plan


def flat_lines(plan: dict) -> list[dict]:
    """Toutes les phrases, dans l'ordre, avec leur chapitre."""
    return [dict(ln, chapter=ci) for ci, ch in enumerate(plan["chapters"]) for ln in ch["lines"]]


@dataclass
class Shot:
    t0: float
    t1: float
    kind: str                     # "image" | "title" | "chapter" | "end"
    image: str | None = None
    cam: list | None = None
    depth: float = 0.6
    chapter: int = 0
    lines: list[int] = field(default_factory=list)


@dataclass
class Timeline:
    plan: dict
    lines: list[dict]             # {"t0", "t1", "text", "chapter", + champs du plan}
    cards: list[dict]
    duration: float               # fin de la voix (cartons compris)
    shots: list[Shot] = field(default_factory=list)

    @property
    def dur(self) -> float:
        return self.duration + END_SECONDS

    @property
    def nframes(self) -> int:
        return int(round(self.dur * FPS))


def load(episode: Path) -> Timeline:
    plan = read_plan(episode)
    timing = json.loads((episode / "voice" / "timing.json").read_text(encoding="utf-8"))
    src = flat_lines(plan)
    if len(src) != len(timing["lines"]):
        raise ValueError(f"timing.json : {len(timing['lines'])} phrases pour {len(src)} dans plan.json (refaire la voix)")
    lines = [dict(p, t0=x["t0"], t1=x["t1"]) for p, x in zip(src, timing["lines"])]
    tl = Timeline(plan=plan, lines=lines, cards=timing.get("cards", []), duration=timing["duration"])
    tl.shots = build_shots(tl)
    return tl


def build_shots(tl: Timeline) -> list[Shot]:
    """Plans contigus de 0 à la fin : cartons, puis une archive par groupe de phrases (une phrase sans image prolonge
    le plan précédent). Un plan commence au début de sa phrase, ou à la fin du carton qui la précède."""
    events = sorted([(c["t0"], "card", c) for c in tl.cards] + [(ln["t0"], "line", i) for i, ln in enumerate(tl.lines)],
                    key=lambda e: (e[0], e[1] != "card"))
    shots: list[Shot] = []
    for t, kind, x in events:
        if kind == "card":
            shots.append(Shot(x["t0"], x["t1"], x["kind"], chapter=x.get("chapter", 0)))
            continue
        ln = tl.lines[x]
        prev = shots[-1] if shots else None
        if ln.get("image") or prev is None or prev.kind != "image":
            key = ln.get("image") or (next((s.image for s in reversed(shots) if s.kind == "image"), None))
            shots.append(Shot(0.0 if not shots else t, t, "image", image=key, cam=ln.get("cam"),
                              depth=float(ln.get("depth", 0.6)), chapter=ln["chapter"], lines=[x]))
        else:
            prev.lines.append(x)
            if ln.get("cam"):
                prev.cam = ln["cam"]
    shots.append(Shot(tl.duration, tl.dur, "end"))
    for a, b in zip(shots, shots[1:]):       # chaque plan va jusqu'au début du suivant : aucun trou
        a.t1 = b.t0
    shots[0].t0 = 0.0
    return [s for s in shots if s.t1 - s.t0 > 1e-3]


def srt(tl: Timeline, max_chars: int = 84) -> str:
    """Sous-titres YouTube (.srt) : une entrée par phrase, coupée en deux lignes si elle est longue."""
    def ts(t: float) -> str:
        ms = int(round(t * 1000)); h, ms = divmod(ms, 3_600_000); m, ms = divmod(ms, 60_000); s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    out = []
    for i, ln in enumerate(tl.lines, 1):
        text = ln["text"].strip()
        if len(text) > max_chars // 2:
            words, cut, best = text.split(), 0, 1e9
            for k in range(1, len(words)):
                d = abs(len(" ".join(words[:k])) - len(text) / 2)
                if d < best:
                    best, cut = d, k
            text = " ".join(words[:cut]) + "\n" + " ".join(words[cut:])
        out.append(f"{i}\n{ts(ln['t0'])} --> {ts(ln['t1'])}\n{text}\n")
    return "\n".join(out)


def chapters_description(tl: Timeline) -> str:
    """Chapitres de la description YouTube (« 0:00 Introduction », un par carton)."""
    def mmss(t: float) -> str:
        t = int(t); return f"{t // 60}:{t % 60:02d}"

    rows = ["0:00 Introduction"]
    for c in tl.cards:
        if c["kind"] == "chapter":
            rows.append(f"{mmss(c['t0'])} {tl.plan['chapters'][c['chapter']]['title']}")
    return "\n".join(rows)
