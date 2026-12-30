"""Description YouTube d'un épisode (format long surtout) : accroche, chapitres, sources, crédits des archives.

Même forme que la description validée à la main pour Béhanzin le 13/12 : courte (YouTube refusait la version longue
avec toutes les adresses), chapitres en tête de ligne (0:00 …) que YouTube reconnaît seul, crédits Creative Commons
regroupés par auteur (chaque auteur et chaque licence cités, comme l'exigent CC BY et CC BY-SA).
"""
from __future__ import annotations

import json
import re
import urllib.parse
from collections import defaultdict
from pathlib import Path

LIBRE = re.compile(r"(?i)public domain|domaine public|cc0|^pd|no known restrictions|met open access")
MAX_CHARS = 4500
MAX_SHORT = 2000                         # la même légende part sur TikTok (2 200 signes au plus)
SIGNATURE = "Abonne-toi à Avant les Frontières pour explorer l'histoire de l'Afrique : un roi, un objet, un royaume."


def _source_name(s: str) -> str | None:
    m = re.match(r"https?://(\S+)", s.strip())
    if not m:
        return None
    url = "https://" + m.group(1)
    host = urllib.parse.urlparse(url).netloc.removeprefix("www.")
    path = urllib.parse.unquote(urllib.parse.urlparse(url).path)
    if "wikipedia" in host or host.endswith("wikipedia.com"):
        return "Wikipédia (" + path.rsplit("/", 1)[-1].replace("_", " ") + ")"
    if "commons.wikimedia" in host:
        return None                                    # une archive, déjà dans les crédits
    return host


def sources_line(plan: dict) -> str:
    names = []
    for s in plan.get("sources", []):
        n = _source_name(s)
        if n and n not in names:
            names.append(n)
    wiki = [n[len("Wikipédia ("):-1] for n in names if n.startswith("Wikipédia (")]
    other = [n for n in names if not n.startswith("Wikipédia (")]
    parts = ([f"Wikipédia ({', '.join(wiki)})"] if wiki else []) + other
    return "Sources : " + ", ".join(parts) + "." if parts else ""


def _author(a: str | None) -> str:
    a = re.sub(r"(?i)anonymous\s*unknown author|unknown author|auteur inconnu", "", a or "").strip(" ,;")
    return a or "auteur inconnu"


def credits_line(credits: dict) -> str:
    free = 0
    by_author: dict[str, set] = defaultdict(set)
    for c in credits.values():
        lic = (c.get("license") or "").strip()
        if LIBRE.search(lic):
            free += 1
            continue
        by_author[_author(c.get("author"))].add(re.sub(r"(?i)\bigo\b", "IGO", lic))
    parts = [f"{a} ({', '.join(sorted(ls))})" for a, ls in sorted(by_author.items(), key=lambda x: x[0].lower())]
    head = f"Images : Wikimedia Commons, The Met, Library of Congress. {free} archives du domaine public ou CC0."
    return head + (" Sous licence Creative Commons : " + ", ".join(parts) + "." if parts else "")


def reconstitutions_line(episode: Path, plan: dict) -> str:
    """Rubrique « Reconstitutions » : les images générées, séparées des archives (docs, « Images »)."""
    fiches = plan.get("reconstitutions") or {}
    used = {s.get("image") for s in plan.get("shots", []) if s.get("type") == "reconstitution"}
    sujets = [f.get("sujet", k) for k, f in fiches.items() if k in used]
    if not sujets:
        return ""
    reg_f = episode / "img" / "reconstitutions.json"
    reg = json.loads(reg_f.read_text(encoding="utf-8")) if reg_f.exists() else {}
    model = " ; ".join(dict.fromkeys(r["licence"] for r in reg.values() if r.get("licence"))) or "modèle FLUX.1 [schnell]"
    return ("Reconstitutions (images générées par IA d'après les sources, signalées « RECONSTITUTION » à l'écran ; "
            f"ce ne sont pas des archives) : {' ; '.join(sujets)}. Modèle : {model}.")


def chapters(episode: Path) -> list[str]:
    f = episode / "out" / "chapitres.txt"
    return [ln for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()] if f.exists() else []


def videos_liees(plan: dict) -> str:
    """Les vidéos de la chaîne à regarder ensuite (`"videos_liees"`, 1 à 3), après les chapitres."""
    vs = [v for v in plan.get("videos_liees") or [] if isinstance(v, dict) and v.get("titre") and v.get("url")][:3]
    return "\n".join(["À découvrir sur la chaîne :", *(f"• {v['titre']}\n{v['url']}" for v in vs)]) if vs else ""


def miniature_line(plan: dict) -> str:
    return "Miniature : image créée en partie par IA, ce n'est pas une archive." if plan.get("miniature_decor") or plan.get("miniature_ia") else ""


def _json(f: Path) -> dict:
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def build_short(episode: Path, legende: str) -> str:
    """Description d'un Short (30/12/2026) : la légende d'abord, puis en deux ou trois lignes les sources et les auteurs des images,
    des voix et des sons (CC BY et CC BY-SA l'exigent). Trop long : les sources se résument, jamais les crédits."""
    from .paroles import credits_text
    plan, cred = _json(episode / "plan.json"), _json(episode / "img" / "credits.json")
    noms = [n for s in plan.get("sources", []) if (n := _source_name(s))]
    noms = list(dict.fromkeys("Wikipédia" if n.startswith("Wikipédia") else n for n in noms))
    images = {k: v for k, v in cred.items() if not k.startswith("parole:")}
    cc: dict[str, set] = defaultdict(set); libres = 0
    for c in images.values():
        lic = (c.get("license") or "").strip()
        if LIBRE.search(lic):
            libres += 1
        else:
            cc[_author(c.get("author"))].add(lic)
    im = [f"{a} ({', '.join(sorted(x))})" for a, x in sorted(cc.items(), key=lambda x: x[0].lower())]
    if libres:
        im.append(f"{libres} archive{'s' if libres > 1 else ''} du domaine public ou CC0")
    sons = _json(episode / "build" / "sons.json").get("credits", [])
    ia = miniature_line(plan)
    lignes = ["Images : " + ", ".join(im) + "." if im else "", credits_text(cred), "Sons (Freesound) : " + ", ".join(sons) + "." if sons else "",
              reconstitutions_line(episode, plan), ia]
    for src in ("Sources : " + ", ".join(noms) + "." if noms else "", ""):
        texte = legende.strip() + "\n\n" + "\n".join(x for x in [src, *lignes] if x)
        if len(texte) <= MAX_SHORT:
            break
    return texte.strip()


def build(episode: Path, extra_hashtags: str = "") -> str:
    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    cred_f = episode / "img" / "credits.json"
    credits = json.loads(cred_f.read_text(encoding="utf-8")) if cred_f.exists() else {}
    caption = plan.get("caption") or plan.get("title", "")
    tags = " ".join(dict.fromkeys(re.findall(r"#\w+", caption) + re.findall(r"#\w+", extra_hashtags)))
    hook = re.sub(r"\s*#\w+", "", caption).strip()
    sons_f = episode / "build" / "sons.json"
    sons_cred = json.loads(sons_f.read_text(encoding="utf-8")).get("credits", []) if sons_f.exists() else []
    sound_line = ("Sons : Freesound. Sous licence Creative Commons : " + ", ".join(sons_cred) + ".") if sons_cred else ""
    from .paroles import credits_text
    paroles_line = credits_text(credits)
    credits = {k: v for k, v in credits.items() if not k.startswith("parole:")}
    # 30/12/2026 (créateur) : ce qui sert au spectateur d'abord, les crédits à la fin, après un filet
    blocks = [hook, SIGNATURE, "\n".join(chapters(episode)), videos_liees(plan), sources_line(plan), tags, "---", paroles_line,
              credits_line(credits), reconstitutions_line(episode, plan), miniature_line(plan), sound_line]
    text = "\n\n".join(b for b in blocks if b)
    if len(text) > MAX_CHARS:                       # trop long : les sources détaillées sautent, jamais les crédits
        blocks[4] = "Sources : voir les références citées dans la vidéo."
        text = "\n\n".join(b for b in blocks if b)
    return text
