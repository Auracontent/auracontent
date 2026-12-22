"""Légende des réseaux sociaux générée par le LLM à partir du script complet."""
from __future__ import annotations

import re
import unicodedata

HASHTAG_RE = re.compile(r"#[^\s#]+")

CAPTION_PROMPT = """Voici le texte exact de ma vidéo TikTok/Shorts ({title}) :
"{script}"

Rédige une légende ultra-captivante.
Règles :
1. 1ère ligne très accrocheuse avec un emoji.
2. 1 ou 2 phrases courtes pour teaser le contenu sans le spoiler.
3. Termine par une question courte pour inciter aux commentaires.
4. Ajoute 4 hashtags pertinents, en t'inspirant de : {hashtags}
Ne mets pas de guillemets autour de ta réponse, pas de préambule : renvoie uniquement la légende."""


def _fold(tag: str) -> str:
    """#MinuteMystère -> #minutemystere (comparaison sans casse ni accents)."""
    return "".join(c for c in unicodedata.normalize("NFD", tag.lower()) if unicodedata.category(c) != "Mn")


def apply_hashtag_rules(caption: str, brand_hashtag: str | None = None, banned_hashtags=()) -> str:
    """Retire les hashtags interdits (ancien nom de chaîne) et ajoute le hashtag de marque s'il manque.

    Sans `brand_hashtag` ni `banned_hashtags` (autres chaînes), la légende est rendue telle quelle.
    """
    banned = {_fold(h) for h in banned_hashtags or ()}
    if banned:
        caption = HASHTAG_RE.sub(lambda m: "" if _fold(m.group(0).rstrip(".,;:!?")) in banned else m.group(0), caption)
        caption = "\n".join(re.sub(r"[ \t]{2,}", " ", line).strip() for line in caption.splitlines()).strip()
    brand = (brand_hashtag or "").strip()
    if brand and _fold(brand) not in {_fold(h) for h in HASHTAG_RE.findall(caption)}:
        caption = f"{caption} {brand}".strip()
    return caption


def apply_caption_footer(caption: str, footer: str | None = None) -> str:
    """Mention fixe (`publish.caption_footer`, ex. avertissement) ajoutée une fois ; absente = inchangé."""
    footer = (footer or "").strip()
    if not footer or footer in caption:
        return caption
    return f"{caption.rstrip()}\n\n{footer}"


def generate_caption(llm, title: str, scenes: list[dict], fallback_hashtags: str = "",
                     brand_hashtag: str | None = None, banned_hashtags=(), routing: dict | None = None,
                     footer: str | None = None) -> str:
    """`routing` : modèles autorisés (tâche simple, voir BaseBrain.simple_routing)."""
    caption = _generate_caption(llm, title, scenes, fallback_hashtags, routing or {})
    return apply_hashtag_rules(apply_caption_footer(caption, footer), brand_hashtag, banned_hashtags)


def _generate_caption(llm, title: str, scenes: list[dict], fallback_hashtags: str = "",
                      routing: dict | None = None) -> str:
    fallback = f"{title} {fallback_hashtags}".strip()
    script = " ".join(str(s.get("text", "")) for s in scenes)
    messages = [{
        "role": "user",
        "content": CAPTION_PROMPT.format(title=title, script=script[:3000], hashtags=fallback_hashtags or "#PourToi"),
    }]
    try:
        caption = llm.call_with_fallback(messages, temperature=0.8, max_completion_tokens=300,
                                         **(routing or {})).strip().strip('"')
        return caption or fallback
    except Exception as e:
        print(f"⚠️ Légende IA impossible ({e}), légende de secours.")
        return fallback


def choose_playlist(rules: list[dict], title: str, caption: str) -> str | None:
    """Titre de la playlist d'une vidéo : la 1re règle dont un hashtag est dans la légende, sinon la 1re dont un mot
    (accents et casse ignorés, mot entier) est dans le titre ou la légende, sinon la règle `defaut: true`.

    Règle (config/channels/<chaîne>.yaml, `publish.playlists`) :
      {titre: "Napoléon est passé par là", hashtags: ["#napoleonicietla"], mots: ["napoléon", "bonaparte"]}"""
    import re
    import unicodedata

    def norm(t: str) -> str:
        t = unicodedata.normalize("NFKD", (t or "").lower().replace("’", "'"))
        return "".join(c for c in t if not unicodedata.combining(c))

    cap, text = norm(caption), norm(f"{title} {caption}")
    tags = set(re.findall(r"#\w+", cap))
    for r in rules:
        if tags & {norm(h) for h in r.get("hashtags", [])}:
            return r["titre"]
    for r in rules:
        if any(re.search(r"(?<!\w)" + re.escape(norm(m)) + r"(?!\w)", text) for m in r.get("mots", [])):
            return r["titre"]
    return next((r["titre"] for r in rules if r.get("defaut")), None)
