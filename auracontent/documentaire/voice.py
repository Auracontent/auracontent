"""Voix d'un documentaire : une prise Gemini par chapitre (environ une minute), découpée en phrases par le moteur des
shorts d'archives (`archive.voice.generate_lines` : WhisperX puis silences), puis recomposée avec les pauses du plan et
un silence pour chaque carton (titre après l'accroche, puis un par chapitre).

Une prise de dix minutes d'un coup se découperait mal et coûterait tout le quota en cas d'échec ; par chapitre, une
erreur ne coûte qu'un chapitre, et un chapitre déjà fait (voice/ch<NN>/lines.npz) n'est pas redemandé.
Une voix enregistrée à la main peut remplacer Gemini : voice/lines/000.wav, 001.wav... (une par phrase, dans l'ordre).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from auracontent.archive import voice as av

from .plan import CARD_SECONDS, LEAD_IN, TITLE_SECONDS, flat_lines, read_plan

SR = av.SR
DEFAULT_STYLE = ("French documentary narrator telling the true story of a great fortune, addressing the listener as 'tu'. "
                 "Warm, confident and intimate, a little ironic, never theatrical. Steady pace, clear diction, "
                 "a short beat before each reveal.")


def chapter_pieces(plan: dict, ci: int, out: Path) -> list[np.ndarray]:
    cache = out / f"ch{ci:02d}" / "lines.npz"
    if cache.exists():
        z = np.load(cache)
        return [z[k] for k in sorted(z.files)]
    sub = {"voice": {"style": DEFAULT_STYLE, **plan.get("voice", {})}, "pronunciation": plan.get("pronunciation", {}),
           "lines": plan["chapters"][ci]["lines"]}
    d = cache.parent; d.mkdir(parents=True, exist_ok=True)
    pieces = av.generate_lines(sub, d)
    np.savez(cache, **{f"{i:03d}": x for i, x in enumerate(pieces)})
    return pieces


def build(episode: Path) -> dict:
    plan = read_plan(episode)
    out = episode / "voice"; out.mkdir(exist_ok=True)
    lines = flat_lines(plan)
    manual = sorted((out / "lines").glob("*.wav")) if (out / "lines").is_dir() else []
    if manual:
        if len(manual) != len(lines):
            raise RuntimeError(f"{len(manual)} fichiers dans voice/lines pour {len(lines)} phrases")
        pieces = [av.trim(av._read(p)) for p in manual]
    else:
        pieces = []
        for ci in range(len(plan["chapters"])):
            print(f"   chapitre {ci} : {len(plan['chapters'][ci]['lines'])} phrases")
            pieces += chapter_pieces(plan, ci, out)
    return compose(plan, lines, pieces, out)


def compose(plan: dict, lines: list[dict], pieces: list[np.ndarray], out: Path) -> dict:
    tempo = float(plan.get("voice", {}).get("tempo", 1.0))
    default_pause = float(plan.get("voice", {}).get("pause", 0.45))
    seq, timing, cards, t = [np.zeros(int(LEAD_IN * SR))], [], [], LEAD_IN
    for i, (ln, x) in enumerate(zip(lines, pieces)):
        if i and ln["chapter"] != lines[i - 1]["chapter"]:             # carton avant chaque nouveau chapitre
            if ln["chapter"] == 1:
                cards.append({"t0": round(t, 3), "t1": round(t + TITLE_SECONDS, 3), "kind": "title", "chapter": 0})
                seq.append(np.zeros(int(TITLE_SECONDS * SR))); t += TITLE_SECONDS
            cards.append({"t0": round(t, 3), "t1": round(t + CARD_SECONDS, 3), "kind": "chapter", "chapter": ln["chapter"]})
            seq.append(np.zeros(int(CARD_SECONDS * SR))); t += CARD_SECONDS
        if len(x) < int(0.2 * SR):
            raise RuntimeError(f"phrase {i} vide ou trop courte dans la voix : « {ln['text'][:40]} »")
        if tempo != 1.0:
            x = av._tempo(x, tempo)
        f = int(0.015 * SR)
        x = x.copy(); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
        timing.append({"t0": round(t, 3), "t1": round(t + len(x) / SR, 3), "text": ln["text"], "chapter": ln["chapter"]})
        seq.append(x); t += len(x) / SR
        if i < len(lines) - 1:
            pause = float(ln.get("pause", default_pause))
            seq.append(np.zeros(int(pause * SR))); t += pause
    av._write(out / "voice.wav", np.concatenate(seq))
    result = {"duration": round(t, 3), "lines": timing, "cards": cards}
    (out / "timing.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"   voix : {len(timing)} phrases, {len(cards)} cartons, {t / 60:.1f} min")
    return result
