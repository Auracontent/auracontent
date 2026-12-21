"""Alignement forcé de la voix sur son texte (WhisperX, https://github.com/m-bain/whisperX, licence BSD-2).

La narration Gemini est lue d'une traite ; on connaît son texte exact. WhisperX aligne ce texte sur l'audio avec un
modèle de phonèmes (wav2vec2, VoxPopuli français de torchaudio) et donne le début et la fin de CHAQUE MOT. Les
frontières de phrases ne sont plus devinées à partir des silences : elles tombent entre le dernier mot d'une phrase et
le premier de la suivante. Les temps des mots servent aussi aux sous-titres (`voice/words.json`).

Dépendances facultatives (installées par le workflow, voir `.github/workflows/generator_video.yml`) :
torch, torchaudio (CPU), transformers, nltk, pandas, et `whisperx` sans ses dépendances de transcription.
Sans elles, ou si l'alignement échoue, `cuts()` renvoie None et voice.py garde son découpage par silences.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

SR = 16000          # fréquence attendue par les modèles d'alignement
MIN_SCORE = 0.35    # sous ce score moyen, l'alignement n'est pas fiable


def _norm(w: str) -> str:
    w = unicodedata.normalize("NFKD", w.lower())
    return "".join(c for c in w if c.isalnum())


def _words(texts: list[str]) -> list[tuple[int, str]]:
    """(phrase, mot) pour chaque mot du texte, dans l'ordre où WhisperX les découpe (espaces)."""
    return [(i, w) for i, t in enumerate(texts) for w in t.strip().split(" ") if w]


def map_words(texts: list[str], aligned: list[dict]) -> list[dict] | None:
    """Rattache chaque mot aligné (`{"word", "start", "end"}`) à sa phrase. Même nombre de mots : correspondance
    directe ; sinon appariement des mots normalisés (accents et ponctuation ignorés). None si moins de 80 % des
    mots du texte retrouvent un temps."""
    ref = _words(texts)
    timed = [w for w in aligned if w.get("start") is not None and w.get("end") is not None]
    if not ref or not timed:
        return None
    out: list[dict] = []
    if len(timed) == len(ref):
        pairs = list(zip(ref, timed))
    else:
        a, b = [_norm(w) for _, w in ref], [_norm(w["word"]) for w in timed]
        pairs = []
        for blk in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
            pairs += [(ref[blk.a + k], timed[blk.b + k]) for k in range(blk.size)]
        if len(pairs) < 0.8 * len(ref):
            return None
    for (line, word), w in pairs:
        out.append({"line": line, "word": word, "start": round(float(w["start"]), 3), "end": round(float(w["end"]), 3),
                    "score": w.get("score")})
    return out


def cuts_from_words(words: list[dict], n_lines: int) -> list[float] | None:
    """Frontière entre deux phrases : milieu entre la fin du dernier mot de l'une et le début du premier mot de
    l'autre. None si une phrase n'a aucun mot aligné ou si les frontières ne sont pas croissantes."""
    first, last = {}, {}
    for w in words:
        first.setdefault(w["line"], w["start"])
        last[w["line"]] = max(last.get(w["line"], 0.0), w["end"])
    if set(first) != set(range(n_lines)):
        return None
    cuts = []
    for i in range(n_lines - 1):
        a, b = last[i], first[i + 1]
        if b < a - 0.05:          # chevauchement : alignement incohérent
            return None
        cuts.append(round((a + max(a, b)) / 2, 3))
    if any(y <= x for x, y in zip(cuts, cuts[1:])):
        return None
    return cuts


def align_words(wav: Path, texts: list[str], device: str = "cpu") -> list[dict] | None:
    """Mots alignés de la prise `wav` sur `texts` (une entrée par phrase), ou None si WhisperX est absent ou échoue."""
    try:
        import whisperx  # noqa: F401  (import paresseux : dépendance facultative)
    except Exception as e:                      # pas installé (tests, poste local) : repli sur les silences
        print(f"   alignement WhisperX indisponible ({type(e).__name__}) : découpage par silences")
        return None
    try:
        model, meta = whisperx.load_align_model(language_code="fr", device=device)
        audio = whisperx.load_audio(str(wav))
        full = " ".join(t.strip() for t in texts)
        res = whisperx.align([{"text": full, "start": 0.0, "end": len(audio) / SR}], model, meta, audio, device,
                             return_char_alignments=False)
        aligned = res.get("word_segments") or [w for s in res.get("segments", []) for w in s.get("words", [])]
    except Exception as e:
        print(f"   alignement WhisperX en échec ({type(e).__name__}: {str(e)[:120]}) : découpage par silences")
        return None
    words = map_words(texts, aligned)
    if words is None:
        print("   alignement WhisperX : trop de mots sans temps, découpage par silences")
        return None
    scores = [w["score"] for w in words if isinstance(w.get("score"), (int, float))]
    if scores and sum(scores) / len(scores) < MIN_SCORE:
        print(f"   alignement WhisperX peu sûr (score moyen {sum(scores) / len(scores):.2f}) : découpage par silences")
        return None
    return words


def cuts(wav: Path, texts: list[str]) -> tuple[list[float], list[dict]] | None:
    """(frontières des phrases, mots alignés) pour la prise `wav`, ou None (repli sur le découpage par silences)."""
    words = align_words(wav, texts)
    if words is None:
        return None
    c = cuts_from_words(words, len(texts))
    if c is None:
        print("   alignement WhisperX incohérent entre deux phrases : découpage par silences")
        return None
    return c, words


# Contrôle du CONTENU de la prise. L'alignement forcé place toujours le texte attendu, même si Gemini a dit autre
# chose : dans ce cas il étire un mot sur ce qui a été dit à la place. Soumaoro (14/12) : au bloc 2, « mille » sur
# 4,2 s, « Soumaoro » sur 9,7 s (Gemini parlait une autre langue), puis toutes les phrases suivantes décalées.
STRETCH_MIN = 2.2       # un mot ne dure jamais plus de max(2,2 s, 0,3 s + 0,14 s par lettre)
STRETCH_LAST = 3.0      # le dernier mot d'une phrase garde le souffle de fin (« Paris. » 2,4 s, Abomey)
STRETCH_PER_CHAR = 0.14
INNER_GAP = 2.5         # silence de plus de 2,5 s DANS une phrase : la voix s'est arrêtée


def take_problems(words: list[dict], texts: list[str]) -> list[str]:
    """Signes qu'une prise ne dit pas son texte : un mot étiré sur des secondes (paroles en trop, autre langue) ou un
    long silence au milieu d'une phrase (voix arrêtée). Le débit par phrase n'est pas jugé ici : les pauses voulues
    (« Aucun lien direct, ni de territoire, ni d'histoire. ») le faussent ; voice.odd_pieces le juge après découpage.
    Liste vide : la prise suit le texte."""
    out: list[str] = []
    by: dict[int, list[dict]] = {}
    for w in words:
        by.setdefault(w["line"], []).append(w)
    for line, ws in sorted(by.items()):
        for k, w in enumerate(ws):
            d = w["end"] - w["start"]
            limit = max(STRETCH_LAST if k == len(ws) - 1 else STRETCH_MIN, 0.3 + STRETCH_PER_CHAR * len(_norm(w["word"])))
            if d > limit:
                out.append(f"phrase {line + 1} : « {w['word']} » dure {d:.1f} s (paroles qui ne sont pas dans le texte ?)")
        for a, b in zip(ws, ws[1:]):
            if b["start"] - a["end"] > INNER_GAP:
                out.append(f"phrase {line + 1} : silence de {b['start'] - a['end']:.1f} s après « {a['word']} »")
    return out


EDGE_SPEECH = 2.0       # parole tolérée avant le premier mot ou après le dernier (s)
EDGE_RATE = 10.0        # au-delà, la phrase du bord a un débit normal (car./s) : c'est l'alignement qui l'a tassée


def edge_problems(words: list[dict], texts: list[str], total: float, silences: list[tuple[float, float]]) -> list[str]:
    """Paroles avant le premier mot du texte ou après le dernier : consignes lues à voix haute, phrase ajoutée.
    Le silence n'est pas compté. L'alignement peut finir trop tôt (dernière phrase tassée sur 2,5 s, Kouroukan Fouga,
    21/12) : si la phrase du bord, prise jusqu'au bout du son, garde un débit normal, il n'y a rien en trop."""
    def spoken(a: float, b: float) -> float:
        return (b - a) - sum(max(0.0, min(b, y) - max(a, x)) for x, y in silences)
    if not words:
        return []
    first = [w for w in words if w["line"] == words[0]["line"]]
    last = [w for w in words if w["line"] == words[-1]["line"]]
    out = []
    for where, extra, whole, line in (
            ("avant", spoken(0.0, first[0]["start"]), spoken(0.0, first[-1]["end"]), words[0]["line"]),
            ("après", spoken(last[-1]["end"], total), spoken(last[0]["start"], total), words[-1]["line"])):
        if extra > EDGE_SPEECH and len(texts[line]) / max(0.1, whole) < EDGE_RATE:
            out.append(f"{extra:.1f} s de paroles {where} le texte")
    return out


_UNITS = ("zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept "
          "dix-huit dix-neuf").split()
_TENS = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante", 8: "quatre-vingt"}


def _in_words(n: int) -> str:
    if n < 20:
        return _UNITS[n]
    if n < 100:
        t, u = divmod(n, 10)
        if t in (7, 9):
            t, u = t - 1, u + 10
        if u == 0:
            return _TENS[t] + ("s" if t == 8 else "")
        return _TENS[t] + (" et " if u in (1, 11) and t != 8 else "-") + _UNITS[u]
    for size, name in ((1_000_000, "million"), (1000, "mille"), (100, "cent")):
        if n >= size:
            q, r = divmod(n, size)
            head = name if q == 1 and size < 1_000_000 else f"{_in_words(q)} {name}"
            return head + (f" {_in_words(r)}" if r else "")
    raise ValueError(n)


def spell_numbers(text: str) -> str:
    """Nombres en chiffres écrits comme ils se disent, en UN mot (le nombre de mots du texte ne bouge pas). Le modèle
    de phonèmes ne connaît pas les chiffres : « 1998 » comptait 4 signes pour 1,5 s de voix, et les mots voisins
    étaient mal placés (« son après le dernier mot », « trop lente », alors que la prise était juste)."""
    def one(m: re.Match) -> str:
        digits = re.sub(r"\s", "", m[0])
        return re.sub(r"[ -]", "", _in_words(int(digits))) if len(digits) <= 9 else m[0]
    return re.sub(r"(?<!\d)(?:\d{1,3}(?:\s\d{3})+|\d+)(?!\d)", one, text)


def clean_for_alignment(text: str) -> str:
    """Texte tel qu'il est prononcé, sans les signes que le modèle de phonèmes ne connaît pas (« … », « : »)."""
    text = re.sub(r"[«»“”\"…:;!?()\[\]]", " ", spell_numbers(text))
    return re.sub(r"\s+", " ", text).strip()
