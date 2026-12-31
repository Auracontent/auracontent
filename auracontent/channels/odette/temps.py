"""Minutage : la durée des plans se déduit des voix (rien à recaler à la main quand une voix change)."""
from __future__ import annotations

import math

MOTS_MAX = 16             # ponctuation comprise (« ? » et « ! » comptent, séparés par une espace)


def _parties(plan: dict) -> tuple[dict, dict]:
    lignes = {ln["id"]: ln for ln in plan["lignes"]}
    return lignes, {p["id"]: p for p in plan["plans"]}


def verifier(plan: dict) -> list[str]:
    """Erreurs du plan, en clair (liste vide = bon)."""
    lignes, plans = _parties(plan)
    err = []
    if len(lignes) != len(plan["lignes"]):
        err.append("deux répliques portent le même id")
    if len(plans) != len(plan["plans"]):
        err.append("deux plans portent le même id")
    for ln in plan["lignes"]:
        if ln["qui"] not in plan["personnages"]:
            err.append(f"réplique {ln['id']} : personnage inconnu {ln['qui']}")
    dites = [i for p in plan["plans"] for i, _ in p.get("lignes", [])]
    for i in dites:
        if i not in lignes:
            err.append(f"réplique {i} citée dans un plan mais absente de « lignes »")
    for ln in plan["lignes"]:
        if len(ln["texte"].replace("'", " ").split()) > MOTS_MAX:
            err.append(f"réplique {ln['id']} : trop longue ({MOTS_MAX} mots au plus)")
    pub = plan.get("publication", {})
    for champ in ("titre", "description", "commentaire", "miniature"):
        if not pub.get(champ):
            err.append(f"publication : « {champ} » manque (le créateur le recopie sur YouTube et TikTok)")
    if len(pub.get("titre", "")) > 70:
        err.append("publication : titre de 70 caractères au plus")
    for i in lignes:
        if dites.count(i) != 1:
            err.append(f"réplique {i} : dite {dites.count(i)} fois (il en faut une)")
    for p in plan["plans"]:
        if not (p.get("duree") or p.get("jusqua") or p.get("lignes")):
            err.append(f"plan {p['id']} : ni « duree », ni « lignes », ni « jusqua »")
    for qui, perso in plan["personnages"].items():
        if perso.get("comme", qui) not in plan["personnages"]:
            err.append(f"personnage {qui} : « comme » inconnu")
    return err


def estimer(plan: dict) -> dict:
    """Minutage d'essai sans voix, d'après la longueur des textes : pour dessiner sans dépenser de quota Gemini."""
    d = {ln["id"]: round(0.3 + len(ln["texte"]) / 21, 2) for ln in plan["lignes"]}
    bouche = {i: [round(abs(math.sin(k * 0.55)), 2) for k in range(int(x * 24) + 1)] for i, x in d.items()}
    return calculer(plan, d, bouche) | {"essai": True}


def calculer(plan: dict, durees: dict[str, float], levres: dict[str, list[float]] | None = None) -> dict:
    """Temps absolus. Un plan dure `duree`, ou jusqu'à la fin de sa dernière réplique (ou de `jusqua`) + `fin`.
    Le temps d'une réplique est compté depuis le début du plan pour la première, depuis la fin de la précédente ensuite."""
    par_id, _ = _parties(plan)
    t, plans, lignes, fins = 0.0, [], [], {}
    for p in plan["plans"]:
        curseur = t
        for i, attente in p.get("lignes", []):
            a = curseur + attente
            curseur = fins[i] = a + durees[i]
            lignes.append({"id": i, "qui": par_id[i]["qui"], "texte": par_id[i]["texte"], "t0": round(a, 3),
                           "t1": round(curseur, 3), "levres": (levres or {}).get(i, [])})
        if p.get("duree"):
            b = t + p["duree"]
        else:
            b = (fins[p["jusqua"]] if p.get("jusqua") else curseur) + p.get("fin", 0.2)
        b = round(max(b, t + 0.3) * 24) / 24                       # une coupe tombe sur une image
        plans.append({"id": p["id"], "t0": round(t, 4), "t1": round(b, 4), "saut": bool(p.get("saut")),
                      "etiquette": p.get("etiquette")})
        t = b
    return {"duree": round(t, 4), "plans": plans, "lignes": lignes}
