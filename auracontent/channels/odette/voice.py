"""Voix des personnages : UNE requête Gemini par personnage (toutes ses répliques d'un coup), gardée tant que ses
répliques ne changent pas. Une voix enregistrée à la main la remplace : déposer voice/main/<id>.wav (ex. a1.wav)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from . import temps
from .voix_base import SR, _generate_block, _read, _write, trim

IPS = 24          # images par seconde du film


def levres(x: np.ndarray) -> list[float]:
    """Ouverture de la bouche, 0 à 1, une valeur par image."""
    h = SR // IPS
    e = np.array([np.sqrt(np.mean(x[max(0, i - h // 2): i + h // 2 + 1] ** 2)) for i in range(0, len(x), h)])
    haut = np.percentile(e, 92) + 1e-9
    return [round(float(v), 2) for v in np.clip((e / haut - 0.12) / 0.8, 0, 1)]


def groupes(plan: dict) -> dict[str, list[dict]]:
    """Répliques par voix : « comme » fait dire les répliques d'un double par la même voix, dans la même prise."""
    out: dict[str, list[dict]] = {}
    for ln in plan["lignes"]:
        out.setdefault(plan["personnages"][ln["qui"]].get("comme", ln["qui"]), []).append(ln)
    return out


def _prise(perso: dict, lignes: list[dict], dossier: Path) -> dict[str, np.ndarray]:
    sous = {"voice": {"name": perso["voix"], "style": perso["style"]},
            "lines": [{"text": ln["texte"], "say": ln.get("dit"), "direction": ln.get("direction")} for ln in lignes]}
    cle = hashlib.sha1(json.dumps(sous, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
    d = dossier / "prises" / cle
    if not all((d / f"{ln['id']}.wav").exists() for ln in lignes):
        d.mkdir(parents=True, exist_ok=True)
        for ln, x in zip(lignes, _generate_block(sous, d)):
            _write(d / f"{ln['id']}.wav", x)
    return {ln["id"]: _read(d / f"{ln['id']}.wav") for ln in lignes}


def build(episode: Path) -> dict:
    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    if err := temps.verifier(plan):
        raise RuntimeError("plan.json : " + " ; ".join(err))
    out = episode / "voice"
    (out / "lignes").mkdir(parents=True, exist_ok=True)
    voix: dict[str, np.ndarray] = {}
    for qui, lignes in groupes(plan).items():
        main = {ln["id"]: out / "main" / f"{ln['id']}.wav" for ln in lignes}
        manque = [ln for ln in lignes if not main[ln["id"]].exists()]
        voix |= {i: trim(_read(p)) for i, p in main.items() if p.exists()}
        if manque:
            print(f"   voix : {qui}, {len(manque)} réplique(s)")
            voix |= _prise(plan["personnages"][qui], manque, out)
    for ln in plan["lignes"]:
        x = voix[ln["id"]]
        if len(x) < int(0.2 * SR):
            raise RuntimeError(f"réplique {ln['id']} vide ou trop courte : « {ln['texte']} »")
        actif = x[np.abs(x) > 0.02]
        niveau = float(np.sqrt(np.mean(actif ** 2))) if len(actif) else 0.0
        x = np.clip(x * min(8.0, 0.16 / max(niveau, 1e-3)), -1, 1)       # toutes les répliques au même niveau
        voix[ln["id"]] = x
        _write(out / "lignes" / f"{ln['id']}.wav", x)
    res = temps.calculer(plan, {i: len(x) / SR for i, x in voix.items()}, {i: levres(x) for i, x in voix.items()})
    (out / "temps.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    print(f"   {len(plan['lignes'])} répliques, film de {res['duree']:.1f} s")
    return res
