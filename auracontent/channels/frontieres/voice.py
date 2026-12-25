"""Voix off dirigée d'un short d'archives.

Le réalisateur écrit dans plan.json la voix Gemini et une consigne de jeu propre à l'histoire, puis, pour chaque
phrase, le temps de silence qui la suit (`pause`) et, s'il le faut, une indication de jeu (`direction`).

Toute la narration part en UNE requête Gemini (quota), phrase par phrase. Le fichier est ensuite découpé aux
silences, chaque phrase est rognée de ses blancs, puis la narration est recomposée avec les pauses du plan :
c'est ce qui donne le temps avant un retournement et le silence après une révélation.

Moteur : Chatterbox Multilingual en principal (voix_chatterbox.py : prises contrôlées, la meilleure gardée) ; si une
phrase reste mauvaise ou si Chatterbox manque, TOUT l'épisode passe en Gemini, voix Orus (ce fichier). Jamais deux
voix dans une vidéo ; le moteur retenu et la raison vont dans voice/moteur.json.
Pas de voix de secours robotique : si Gemini ne répond pas non plus, l'étape échoue et la vidéo n'est pas produite.
Une voix enregistrée à la main remplace les deux : déposer voice/lines/00.wav, 01.wav... (une par phrase du narrateur).
Paroles d'archives (paroles.py) : une phrase `"parole"` n'est pas lue, l'extrait de la vraie voix prend sa place,
au niveau de la narration, sans le traitement « radio » du narrateur.
"""
from __future__ import annotations

import json
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 24000
DEFAULT_VOICE = "Orus"   # voix de la chaîne (ferme, posée)
# Modèles Gemini de la chaîne, le plus naturel d'abord (tous gratuits) ; le service passe au suivant s'il échoue.
GEMINI_MODELS = ["gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
# Direction façon comédien (profil, scène, notes du réalisateur) : décrire une personne dans une pièce, pas une
# liste d'adjectifs ; laisser de la marge au modèle. Le `style` du plan s'ajoute aux notes du réalisateur.
AUDIO_PROFILE = ("AUDIO PROFILE: A French historian in his forties who tells stories for a living. Warm, low voice, "
                 "close to the microphone. He knows the story by heart and is still a little amazed by it.")
SCENE = ("THE SCENE: A quiet study at night, one lamp on. He is telling this true story to one friend sitting "
         "across the table, not reading it. He breathes naturally between sentences.")
# Format long : la voix des grands documentaires d'histoire de YouTube, très grave, très basse, tout près du micro.
AUDIO_PROFILE_LONG = ("AUDIO PROFILE: A French documentary narrator with a very deep, low, resonant voice. He speaks "
                      "quietly, very close to the microphone, almost confiding; grave and calm, never theatrical, "
                      "never loud.")
SCENE_LONG = ("THE SCENE: Late at night in a dark, quiet sound booth. He narrates a long true story for a film and "
              "holds the listener with calm, low tone and silences rather than volume.")
# 21/12/2026 : huit minutes d'une voix grave toujours au même débit lassent. Avec `"voice": {"rythme": "vivant"}`
# (nouveaux épisodes longs ; les épisodes en cours de lecture gardent leur direction, pour garder le même timbre d'un
# bloc à l'autre), la voix reste grave et proche, mais son rythme suit le récit.
RYTHME_VIVANT = ("He is never monotonous: a little faster and tenser when the action moves (an attack, a flight, a "
                 "betrayal), slower and lower just before a reveal, with a hint of disbelief on the most surprising "
                 "facts. Same deep, close voice throughout.")
DEFAULT_STYLE = ("Natural, unhurried storytelling, like real speech, never like an announcer or a reading. "
                 "Let sentences land; a short breath before a reveal. Respectful and sober: just the facts.")
ROOM_TONE_DB = -64       # « silence de pièce » sous toute la voix : jamais de silence numérique absolu


def _read(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def _write(path: Path, x: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def trim(x: np.ndarray, pad: float = 0.06, floor_db: float = -38) -> np.ndarray:
    """Retire les blancs au début et à la fin d'une phrase (énergie par fenêtres de 10 ms)."""
    hop = int(0.01 * SR)
    n = len(x) // hop
    if n == 0:
        return x
    rms = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    on = np.where(db > max(floor_db, db.max() - 40))[0]
    if len(on) == 0:
        return x
    a = max(0, on[0] * hop - int(pad * SR))
    b = min(len(x), (on[-1] + 1) * hop + int(pad * SR))
    return x[a:b]


# Format long : jamais de chuchotement. Un chuchotement s'aligne mal et Gemini en fait des souffles et des silences
# (Soumaoro, 14/12 : « Opening line almost a whisper », les 3 prises refusées dès la première phrase).
_WHISPER = re.compile(r"(almost |nearly )?(a )?(whisper(ed|ing)?|chuchot\w*|held breath)", re.I)
QUIET = "very quiet but every word clearly voiced"


def _no_whisper(text: str) -> str:
    return _WHISPER.sub(QUIET, text)


def prompt_for(plan: dict, texts: list[str], plain: bool = False) -> tuple[str, dict]:
    """Consigne façon comédien et texte CONTINU (une phrase par ligne, sans numéros) : une liste numérotée avec des
    silences imposés donnait un rythme récité. Les phrases sont recoupées ensuite (alignement mot à mot).

    Les indications de jeu désignent une ligne par son rang (« line 4 »), jamais en citant son texte : une phrase
    française hors du TRANSCRIPT risque d'être lue en plus. `plain` : consigne minimale, sans notes ni style (dernier
    essai quand les prises dirigées ne suivent pas le texte)."""
    v = plan.get("voice", {})
    long = plan.get("format") == "long"
    fix = _no_whisper if long else (lambda t: t)
    rule = ("Read the French transcript below exactly as written, in French, every line once and in order, up to the "
            "very last line. Say nothing else. Pause briefly at the end of each line.")
    if plain:
        header = [AUDIO_PROFILE_LONG if long else AUDIO_PROFILE, rule]
    else:
        notes = [DEFAULT_STYLE] + ([RYTHME_VIVANT] if long and v.get("rythme") == "vivant" else []) \
            + ([fix(v["style"])] if v.get("style") else [])
        notes += [f"Line {i + 1} of the transcript: {fix(ln['direction'])}"
                  for i, ln in enumerate(plan["lines"]) if ln.get("direction")]
        header = [AUDIO_PROFILE_LONG if long else AUDIO_PROFILE, SCENE_LONG if long else SCENE,
                  "DIRECTOR'S NOTES:\n" + "\n".join(f"- {n}" for n in notes), rule]
    body = "\n".join(texts)
    speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v.get("name") or DEFAULT_VOICE}}}
    return "\n\n".join(header) + "\n\nTRANSCRIPT:\n" + body, speech


def script_for(plan: dict, texts: list[str], plain: bool = False) -> dict:
    """Requête des modèles qui lisent leur texte mot pour mot (Gemini 3.8) : la narration SEULE dans `text`, la
    direction de jeu dans `style`. Direction courte : trop longue, elle fait dériver la voix. Mêmes règles que
    `prompt_for` (rang des lignes, pas de chuchotement en format long, `plain` au dernier essai)."""
    v = plan.get("voice", {})
    long = plan.get("format") == "long"
    fix = _no_whisper if long else (lambda t: t)
    style = [(AUDIO_PROFILE_LONG if long else AUDIO_PROFILE).removeprefix("AUDIO PROFILE: ")]
    if not plain:
        style.append(DEFAULT_STYLE)
        if long and v.get("rythme") == "vivant":
            style.append(RYTHME_VIVANT)
        if v.get("style"):
            style.append(fix(v["style"]))
        style += [f"Line {i + 1}: {fix(ln['direction'])}" for i, ln in enumerate(plan["lines"]) if ln.get("direction")]
    style.append("A brief pause at the end of each line.")
    return {"text": "\n".join(texts), "style": " ".join(style)}


def longest_gaps(total: float, weights: list[float], silences: list[tuple[float, float]],
                 ratio: float = 3.5) -> list[float] | None:
    """Repli quand `split_points` échoue : Gemini marque une pause d'environ une seconde après chaque phrase, donc
    les n-1 silences les plus longs sont les fins de phrases. On les prend, dans l'ordre, et on vérifie que chaque
    morceau a une durée plausible pour la longueur de son texte (entre 1/ratio et ratio fois l'attendu)."""
    n = len(weights)
    if n < 2:
        return []
    inner = [(a, b) for a, b in silences if 0.3 < (a + b) / 2 < total - 0.3]
    if len(inner) < n - 1:
        return None
    cuts = sorted((a + b) / 2 for a, b in sorted(inner, key=lambda s: s[1] - s[0], reverse=True)[: n - 1])
    bounds = [0.0] + cuts + [total]
    per_char = total / sum(weights)
    for w, x0, x1 in zip(weights, bounds, bounds[1:]):
        expected = max(0.4, w * per_char)
        if not (expected / ratio <= x1 - x0 <= expected * ratio):
            return None
    return cuts


MAX_RATE_DEVIATION = 1.6   # débit d'une phrase : entre 1/1,6 et 1,6 fois le débit moyen de la prise


def _speech(bounds: list[float], gaps: dict[float, float]) -> list[float]:
    """Durée parlée de chaque morceau : la moitié de chaque silence de coupe n'est pas de la parole."""
    return [max(0.05, b - a - gaps.get(a, 0) / 2 - gaps.get(b, 0) / 2) for a, b in zip(bounds, bounds[1:])]


def rate_deviation(total: float, weights: list[float], cuts: list[float],
                   silences: list[tuple[float, float]]) -> float:
    """Écart du débit le plus anormal (1 = toutes les phrases au même débit). Une phrase de 41 caractères dite en
    1,3 s (31 car./s, Notre-Dame le 2/12) alors que la prise est à 15 car./s donne ~2 : le découpage est faux."""
    gaps = {(a + b) / 2: b - a for a, b in silences}
    speech = _speech([0.0] + list(cuts) + [total], gaps)
    rate = sum(speech) / sum(weights)
    return max(max(d / max(0.6, w * rate), max(0.6, w * rate) / d) for w, d in zip(weights, speech))


def inner_pauses(text: str) -> int:
    """Respirations attendues DANS une phrase : virgules, deux-points, points-virgules, points de suspension et
    points intérieurs (« Elle a failli disparaître. Elle a couronné un empire. »)."""
    body = text.strip().rstrip(".!?…» ")
    return len(re.findall(r"[,;:]|…|\.\s", body))


def coherent_cuts(total: float, weights: list[float], silences: list[tuple[float, float]],
                  pause_bonus: float = 0.35, inner: list[int] | None = None) -> list[float] | None:
    """Toutes les frontières choisies ENSEMBLE (programmation dynamique) parmi les silences : chaque phrase doit avoir
    un débit proche du débit moyen de la prise, et les vraies pauses (Gemini en marque ~1 s après chaque phrase)
    sont préférées aux respirations dans une phrase. `split_points` plaçait chaque frontière seule, au prorata des
    caractères : une erreur se propageait aux phrases suivantes. `inner` : respirations attendues dans chaque phrase
    (ponctuation) ; un morceau qui contient plus de silences que sa phrase n'a de virgules est pénalisé."""
    n = len(weights)
    if n < 2:
        return []
    cand = sorted(((a + b) / 2, b - a) for a, b in silences if 0.3 < (a + b) / 2 < total - 0.3)
    if len(cand) < n - 1:
        return None
    speech_total = total - sum(L for _, L in cand) * 0.5
    rate = speech_total / sum(weights)
    pos = [0.0] + [m for m, _ in cand] + [total]
    gap = [0.0] + [L for _, L in cand] + [0.0]
    K = len(pos)

    def seg_cost(i: int, j: int, k: int) -> float:
        d = max(0.05, pos[j] - pos[i] - gap[i] / 2 - gap[j] / 2)
        c = float(np.log(d / max(0.6, weights[k] * rate)) ** 2)
        if inner is not None:   # silences laissés DANS le morceau, comparés aux virgules de la phrase
            extra = (j - i - 1) - inner[k]
            c += 0.6 * extra if extra > 0 else 0.15 * -extra
        return c

    INF = float("inf")
    best = [[INF] * K for _ in range(n + 1)]
    back = [[-1] * K for _ in range(n + 1)]
    best[0][0] = 0.0
    for k in range(1, n + 1):
        js = [K - 1] if k == n else range(k, K - 1 - (n - k) + 1)
        for j in js:
            bonus = 0.0 if j == K - 1 else -pause_bonus * float(np.log(max(gap[j], 0.05) / 0.3))
            for i in range(k - 1, j):
                if best[k - 1][i] == INF:
                    continue
                c = best[k - 1][i] + seg_cost(i, j, k - 1) + bonus
                if c < best[k][j]:
                    best[k][j], back[k][j] = c, i
    if best[n][K - 1] == INF:
        return None
    cuts, j = [], K - 1
    for k in range(n, 0, -1):
        j = back[k][j]
        if k > 1:
            cuts.append(pos[j])
    return sorted(cuts)


def cut_points(eng, path: Path, total: float, weights: list[float], inner: list[int] | None = None) -> list[float] | None:
    """Frontières des phrases dans UNE prise Gemini, sans nouvelle requête (le quota TTS est le goulot). Plusieurs
    seuils de silence ; pour chacun, la répartition cohérente (`coherent_cuts`) et l'ancienne (`split_points`). On
    garde la plus régulière, et seulement si aucune phrase n'a un débit invraisemblable : sinon None (la voix est
    refusée plutôt que publiée avec des sous-titres décalés)."""
    tried = []
    for min_silence, noise_db in ((0.25, -35), (0.18, -35), (0.12, -32)):
        silences = eng.detect_silences(str(path), noise_db=noise_db, min_silence=min_silence)
        for cuts in (coherent_cuts(total, weights, silences, inner=inner), eng.split_points(total, weights, silences),
                     longest_gaps(total, weights, silences)):
            if cuts is not None and len(cuts) == len(weights) - 1:
                tried.append((rate_deviation(total, weights, cuts, silences), cuts))
    if not tried:
        return None
    dev, cuts = min(tried, key=lambda x: x[0])
    print(f"   découpage : écart de débit maximal {dev:.2f} (limite {MAX_RATE_DEVIATION})")
    return cuts if dev <= MAX_RATE_DEVIATION else None


HOP = 0.01            # enveloppe d'énergie : fenêtres de 10 ms
SNAP_SILENCE = 0.8    # une coupe va au vrai silence le plus proche dans cette fenêtre (s)
SNAP_QUIET = 0.4      # sinon au creux d'énergie le plus proche dans cette fenêtre (s)
LOUD_DB = 12          # une coupe à moins de 12 dB sous la parole tombe sur un mot


def envelope(x: np.ndarray) -> np.ndarray:
    """Énergie en dB par fenêtre de 10 ms."""
    hop = int(HOP * SR); n = max(1, len(x) // hop)
    return 20 * np.log10(np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1)) + 1e-9)


def speech_level(env: np.ndarray) -> float:
    """Niveau typique de la parole : médiane des fenêtres actives (à moins de 40 dB du maximum)."""
    act = env[env > env.max() - 40]
    return float(np.median(act)) if len(act) else float(env.max())


def snap(cut: float, env: np.ndarray, silences: list[tuple[float, float]]) -> float:
    """Recolle une coupe approximative sur le vrai silence le plus proche (milieu), sinon sur le creux d'énergie le
    plus bas à ±0,4 s : une coupe ne doit jamais tomber au milieu d'un mot."""
    near = [((a + b) / 2, b - a) for a, b in silences if abs((a + b) / 2 - cut) <= SNAP_SILENCE]
    if near:
        return min(near, key=lambda m: abs(m[0] - cut) - 0.3 * m[1])[0]
    i0 = max(0, int((cut - SNAP_QUIET) / HOP)); i1 = min(len(env), int((cut + SNAP_QUIET) / HOP) + 1)
    if i1 <= i0:
        return cut
    w = env[i0:i1] + 3.0 * np.abs(np.arange(i0, i1) * HOP - cut)   # le plus bas, à distance égale le plus proche
    return (i0 + int(np.argmin(w)) + 0.5) * HOP


def loud_cuts(cuts: list[float], env: np.ndarray) -> list[int]:
    """Indices des coupes qui tombent sur de la parole (énergie à ±20 ms proche du niveau de la parole)."""
    level = speech_level(env)
    bad = []
    for k, c in enumerate(cuts):
        i = int(c / HOP); seg = env[max(0, i - 2): i + 3]
        if len(seg) and seg.max() > level - LOUD_DB:
            bad.append(k)
    return bad


MIN_SPEECH_RATE = 10.0   # caractères du texte par seconde de parole : les prises justes sont entre 14 et 21


def extra_speech(total: float, texts: list[str], silences: list[tuple[float, float]]) -> str | None:
    """Prise bien trop longue pour son texte : Gemini a dit autre chose en plus (ses consignes lues à voix haute,
    Kouroukan Fouga, 21/12 : 102 à 126 s pour ~40 s). Ne dépend pas de WhisperX."""
    spoken = max(0.1, total - sum(b - a for a, b in silences))
    rate = sum(len(t) for t in texts) / spoken
    if spoken < 5 or rate >= MIN_SPEECH_RATE:
        return None
    return f"{spoken:.0f} s de parole pour {sum(len(t) for t in texts)} caractères ({rate:.1f} car./s) : paroles en trop"


def split_take(eng, full: Path, total: float, texts: list[str], out: Path) -> list[float] | None:
    """Frontières des phrases dans la prise. Deux estimations : l'alignement mot à mot (WhisperX, align.py) et le
    découpage par silences (`cut_points`). Chaque coupe est ensuite RECOLLÉE au vrai silence le plus proche (`snap`) :
    WhisperX dit à peu près où finit la phrase, le son dit où couper. On garde l'estimation dont aucune coupe ne tombe
    sur un mot ; si les deux en coupent un, None (la voix est refusée plutôt que publiée coupée).
    Malpasset (2/12) : l'alignement seul, sur 50 s d'un bloc, coupait « …une loi autorise à épouser » en plein mot."""
    from . import align
    clean = [align.clean_for_alignment(t) for t in texts]
    weights = [len(t) for t in clean]
    env = envelope(_read(full))
    silences = eng.detect_silences(str(full), noise_db=-35, min_silence=0.12) if eng is not None else []
    extra = extra_speech(total, clean, silences) if eng is not None else None
    if extra:
        print(f"   ❌ la prise ne suit pas le texte : {extra}")
        return None
    candidates = []
    res = align.cuts(full, clean)
    if res is not None:
        cuts, words = res
        (out / "words_raw.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
        problems = align.take_problems(words, clean) + align.edge_problems(words, clean, total, silences)
        if problems:                    # Gemini n'a pas dit le texte : on ne découpe pas une prise fausse
            print("   ❌ la prise ne suit pas le texte :\n" + "\n".join(f"      {p}" for p in problems[:8]))
            return None
        candidates.append(("alignement WhisperX", cuts))
    sil = cut_points(eng, full, total, weights, [inner_pauses(t) for t in texts])
    if sil is not None:
        candidates.append(("silences", sil))
    best = None
    for name, cuts in candidates:
        snapped = [snap(c, env, silences) for c in cuts]
        if any(b <= a + 0.2 for a, b in zip([0.0] + snapped, snapped + [total])):
            print(f"   découpage {name} : coupes trop proches après recollage, écarté"); continue
        bad = loud_cuts(snapped, env)
        moved = max((abs(a - b) for a, b in zip(cuts, snapped)), default=0.0)
        print(f"   découpage {name} : {len(bad)} coupe(s) sur un mot, recollage maximal {moved:.2f} s")
        if not bad:
            return snapped
        if best is None or len(bad) < best[0]:
            best = (len(bad), name, [k + 1 for k in bad])
    if best:
        print(f"   ❌ toutes les découpes tombent sur un mot (meilleure : {best[1]}, après les phrases {best[2]})")
    return None


# une requête Gemini lit au plus ce bloc (~2 min 30 de voix). 800 mots (~5 min) : Gemini dérivait en fin de prise
# (autre langue, phrases sautées, arrêt ; Soumaoro, 14/12). Plus de requêtes, mais le format long se lit sur
# plusieurs jours si le quota du jour est épuisé (VoixIncomplete).
BLOCK_WORDS, BLOCK_LINES = 400, 30
# Change quand la requête Gemini change : les blocs gardés avant sont relus. Format 2 (21/12) : le 1er bloc de
# Soundiata, lu avec les consignes dans le texte, commençait par 25 s de consignes.
BLOCK_FORMAT = "format 2"


def blocks(plan: dict, texts: list[str]) -> list[range]:
    """Découpe la narration en blocs lus chacun d'une traite : un seul bloc pour un Short ; pour un épisode long,
    des blocs d'environ 400 mots, coupés de préférence à un début de chapitre (`"chapitre": true` sur la phrase) :
    si un chapitre commence dans les 6 phrases qui suivent la limite, le bloc va jusqu'à lui (30 % de marge)."""
    lines = plan["lines"]
    n_words = [len(x.split()) for x in texts]
    chapter = [bool(lines[i].get("chapitre") or lines[i].get("repere")) for i in range(len(texts))]
    out, start, words = [], 0, 0
    i = 0
    while i < len(texts):
        over = i > start and (words + n_words[i] > BLOCK_WORDS or i - start >= BLOCK_LINES)
        if i > start and chapter[i] and words > BLOCK_WORDS * 0.85:
            cut = True
        elif over:
            ahead = next((j for j in range(i, min(len(texts), i + 7)) if chapter[j]), None)
            cut = ahead is None or ahead == i or words + sum(n_words[i:ahead]) > BLOCK_WORDS * 1.3
        else:
            cut = False
        if cut:
            out.append(range(start, i)); start, words = i, 0
        words += n_words[i]; i += 1
    out.append(range(start, len(texts)))
    return out


PIECE_RATE_RANGE = (0.45, 1.9)   # débit d'une phrase découpée, rapporté au débit médian du bloc


def odd_pieces(pieces: list[np.ndarray], texts: list[str], lines: list[dict] | None = None) -> list[int]:
    """Phrases découpées dont le débit (caractères par seconde) s'écarte trop de celui du bloc : le découpage a
    décalé le texte sur la voix (chaque morceau porte la fin de la phrase d'avant). Dernier filet, après l'alignement
    ou le découpage par silences : Soumaoro (14/12) avait deux phrases à 0,47 et 0,43 fois le débit du bloc. Une
    phrase avec une indication de jeu (`direction` : « plus lent, un silence avant… ») peut être lente."""
    if len(pieces) < 3:
        return []
    from .align import spell_numbers
    rates = [len(spell_numbers(t)) / max(0.2, len(x) / SR) for t, x in zip(texts, pieces)]
    med = sorted(rates)[len(rates) // 2]
    lo, hi = PIECE_RATE_RANGE
    slow_ok = [bool(lines and i < len(lines) and lines[i].get("direction")) for i in range(len(rates))]
    return [i for i, r in enumerate(rates) if r / med > hi or (r / med < lo and not slow_ok[i])]


class VoixIncomplete(RuntimeError):
    """Format long lu sur plusieurs jours : le quota Gemini du jour est épuisé, les blocs déjà lus sont gardés
    (voice/blocs) et le lancement du lendemain reprend la suite. Ce n'est pas une panne."""

    def __init__(self, done: int, total: int, why: str = ""):
        self.done, self.total = done, total
        super().__init__(f"voix lue à {done}/{total} blocs (quota Gemini du jour atteint{' : ' + why if why else ''}) ; "
                         "la suite sera lue au prochain lancement, après la remise à zéro du quota (vers 9 h)")


def generate_lines(plan: dict, out: Path, attempts: int = 3) -> list[np.ndarray]:
    """Voix Gemini, bloc par bloc (un seul pour un Short), découpée en phrases. Chaque bloc réussi est gardé dans
    voice/blocs/ : relancer après un quota épuisé ne relit que les blocs manquants. Erreur sans voix de secours."""
    from auracontent.services.audios.audio import AudioEngine, audio_duration

    eng = AudioEngine({"engines": ["gemini"], "gemini": {}, "gemini_models": list(GEMINI_MODELS),
                       "pronunciation": plan.get("pronunciation", {})}, output_dir=str(out))
    if "gemini" not in eng.engines:
        raise RuntimeError("GEMINI_API_KEY absent : pas de voix Gemini.")
    texts = [eng.prepare_text(ln.get("say") or ln["text"]) for ln in plan["lines"]]
    parts = blocks(plan, texts)
    cache = out / "blocs"
    cache.mkdir(exist_ok=True)
    # Plusieurs blocs (format long) : tous lus par le même modèle, sinon le timbre change en cours d'épisode. Le modèle
    # du 1er bloc réussi est gardé (blocs/modele.txt) ; s'il n'a plus de quota, on s'arrête et on reprend demain.
    pinned = cache / "modele.txt"
    if len(parts) > 1 and pinned.exists():
        eng.gemini_models = [pinned.read_text(encoding="utf-8").strip()]
    pieces: list[np.ndarray] = []
    for bi, rg in enumerate(parts):
        done = [cache / f"{bi:02d}_{i:03d}.wav" for i in rg]
        sig = "\n".join([BLOCK_FORMAT] + [texts[i] for i in rg])
        sig_file = cache / f"{bi:02d}.txt"
        if all(f.exists() for f in done) and sig_file.exists() and sig_file.read_text(encoding="utf-8") == sig:
            pieces += [_read(f) for f in done]
            continue
        sub = dict(plan, lines=[plan["lines"][i] for i in rg])
        sub_texts = [texts[i] for i in rg]
        got = None
        for k in range(attempts):
            plain = attempts > 1 and k == attempts - 1          # dernier essai : sans notes de jeu
            prompt, speech = prompt_for(sub, sub_texts, plain=plain)
            if plain:
                print(f"   bloc {bi + 1}/{len(parts)} : dernier essai avec une consigne minimale")
            full = out / f"gemini_{bi:02d}_{k}.wav"
            try:
                eng._gemini_request(prompt, speech, full, script=script_for(sub, sub_texts, plain=plain))
            except RuntimeError as e:
                if len(parts) > 1:                  # format long : on garde les blocs lus et on reprend demain
                    raise VoixIncomplete(bi, len(parts), str(e)[:160]) from e
                raise
            if len(parts) > 1 and not pinned.exists():
                pinned.write_text(eng.last_model, encoding="utf-8")
                eng.gemini_models = [eng.last_model]
            total = audio_duration(str(full))
            cuts = split_take(eng, full, total, sub_texts, out)
            if cuts is not None:
                x = _read(full)
                bounds = [0.0] + cuts + [total]
                got = [trim(x[int(a * SR):int(b * SR)]) for a, b in zip(bounds, bounds[1:])]
                bad = odd_pieces(got, sub_texts, sub["lines"])
                if not bad:
                    break
                print(f"   ❌ phrases au débit anormal après découpage : {', '.join(str(i + 1) for i in bad)}")
                got = None
            print(f"   bloc {bi + 1}/{len(parts)} : découpage impossible (essai {k + 1}/{attempts})")
        if got is None:
            raise RuntimeError("la voix Gemini ne se découpe pas en phrases : relancer, ou raccourcir les phrases.")
        for f, x in zip(done, got):
            _write(f, x)
        sig_file.write_text(sig, encoding="utf-8")
        pieces += got
        if len(parts) > 1:
            print(f"   bloc {bi + 1}/{len(parts)} lu ({len(rg)} phrases)")
    generate_lines.model = getattr(eng, "last_model", None) or getattr(generate_lines, "model", None)
    print(f"   voix Gemini : modèle {generate_lines.model}")
    return pieces


def save_reference(pieces: list[np.ndarray], cfg: dict) -> None:
    """Après une voix Gemini réussie : garde 8 à 12 s d'Orus (phrases entières) comme voix à cloner par Chatterbox
    en secours, si la chaîne n'en a pas encore (assets/frontieres/voix/orus_reference.wav, commité par le workflow)."""
    from config.settings import ASSETS_DIR
    path = ASSETS_DIR / cfg["reference_secours"]
    if path.exists():
        return
    gap = np.zeros(int(0.3 * SR), np.float32)
    seq, dur = [], 0.0
    for x in pieces:
        if dur >= 8:
            break
        if dur + len(x) / SR > 12 and dur > 0:
            continue
        seq += [x, gap]; dur += len(x) / SR + 0.3
    if dur >= 5:
        path.parent.mkdir(parents=True, exist_ok=True)
        _write(path, np.concatenate(seq))
        print(f"   voix de référence pour le secours Chatterbox : {path.name} ({dur:.0f} s d'Orus)")


def synthesize(plan: dict, out: Path) -> list[np.ndarray]:
    """Gemini (Orus, modèle 3.8) en principal ; Chatterbox contrôlé en secours si Gemini ne répond pas (quota,
    panne). Jamais deux voix dans une vidéo ; voice/moteur.json dit la voix retenue et pourquoi."""
    from . import voix_chatterbox as cbx
    cfg = cbx.settings(plan)
    name = plan.get("voice", {}).get("name") or DEFAULT_VOICE
    order = [cfg["moteur"]] + [m for m in [cfg.get("secours")] if m and m != cfg["moteur"]]
    errors = []
    for engine in order:
        try:
            if engine == "gemini":
                pieces = generate_lines(plan, out)
                rep = {"moteur": "gemini", "voix": name, "modele": getattr(generate_lines, "model", None)}
                if name == DEFAULT_VOICE:         # la référence du secours reste Orus (les longs parlent en Charon)
                    save_reference(pieces, cfg)
            else:
                from auracontent.services.audios.audio import AudioEngine
                prep = AudioEngine({"engines": [], "pronunciation": plan.get("pronunciation", {})}, output_dir=str(out))
                texts = [prep.prepare_text(ln.get("say") or ln["text"]) for ln in plan["lines"]]
                pieces, rep = cbx.generate(plan, texts, out, cfg, _read)
            rep["echecs_avant"] = errors or None
            (out / "moteur.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"   voix retenue : {engine}" + (f" (après : {'; '.join(errors)})" if errors else ""))
            return pieces
        except VoixIncomplete:
            raise                                 # pas une panne : la lecture continue au prochain lancement
        except Exception as e:                    # noqa: BLE001 : toute panne d'un moteur passe au suivant
            errors.append(f"{engine} : {type(e).__name__}: {str(e)[:200]}")
            print(f"   ⚠️ voix {engine} impossible ({type(e).__name__}: {str(e)[:160]})")
            if engine == "gemini" and plan.get("format") == "long":
                # format long : pas de secours Chatterbox (10 min sur processeur, autre grain de voix) ; les blocs
                # Gemini déjà lus sont gardés pour la relance
                raise RuntimeError("voix Gemini interrompue : " + str(e)) from e
    raise RuntimeError("aucune voix propre : " + " | ".join(errors))


def build(episode: Path) -> dict:
    """Écrit voice/voice.wav et voice/timing.json à partir de plan.json."""
    from . import documentaire, paroles
    from .timeline import date_of
    full_plan = documentaire.appliquer(json.loads((episode / "plan.json").read_text(encoding="utf-8")), date_of(episode))
    # le narrateur ne lit que ses phrases ; les paroles d'archives viennent de leurs extraits (paroles.py)
    plan = dict(full_plan, lines=[ln for ln in full_plan["lines"] if not ln.get("parole")])
    out = episode / "voice"
    out.mkdir(exist_ok=True)
    manual = sorted((out / "lines").glob("*.wav")) if (out / "lines").is_dir() else []
    if manual:
        if len(manual) != len(plan["lines"]):
            raise RuntimeError(f"{len(manual)} fichiers dans voice/lines pour {len(plan['lines'])} phrases")
        narr = [trim(_read(p)) for p in manual]
    else:
        narr = synthesize(plan, out)
    ref = np.concatenate(narr) if narr else np.zeros(SR, np.float32)
    it = iter(narr)
    def archive(ln):
        x = paroles.level_to(paroles.load(episode, ln, _read), ref)
        try:
            fr = paroles.interpret(episode, ln, _read)       # traduction dite en français (sinon voix seule)
        except Exception as e:   # noqa: BLE001 : quota ou panne : la vraie voix reste, sous-titrée
            print(f"   ⚠️ interprète indisponible pour « {ln['parole']} » ({str(e)[:120]}) : voix seule sous-titrée")
            fr = None
        return paroles.mix_dub(x, paroles.level_to(trim(fr), ref)) if fr is not None else x
    pieces = [archive(ln) if ln.get("parole") else next(it) for ln in full_plan["lines"]]
    plan = full_plan
    tempo = float(plan.get("voice", {}).get("tempo", 1.0))
    seq, lines, t = [], [], 0.0
    archive_spans: list[tuple[int, int, np.ndarray]] = []   # paroles d'archives : posées après le traitement
    default_pause = float(plan.get("voice", {}).get("pause", 0.35))
    for i, (ln, x) in enumerate(zip(plan["lines"], pieces)):
        if len(x) < int(0.2 * SR):
            raise RuntimeError(f"phrase {i} vide ou trop courte dans la voix : « {ln['text'][:40]} »")
        if ln.get("parole"):
            start = int(round(t * SR))
            archive_spans.append((start, start + len(x), x))
            lines.append({"t0": round(t, 3), "t1": round(t + len(x) / SR, 3), "text": ln.get("traduction") or ln["text"],
                          "parole": ln["parole"]})
            seq.append(np.zeros(len(x), np.float32)); t += len(x) / SR
        else:
            if tempo != 1.0:
                x = _tempo(x, tempo)
            f = int(0.015 * SR)
            x = x.copy(); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
            lines.append({"t0": round(t, 3), "t1": round(t + len(x) / SR, 3), "text": ln["text"]})
            seq.append(x); t += len(x) / SR
        pause = float(ln.get("pause", default_pause))
        if ln is not plan["lines"][-1]:
            seq.append(np.zeros(int(pause * SR))); t += pause
    raw = np.concatenate(seq)
    from auracontent.services.audios.audio import crackles
    bursts = crackles(raw, SR)
    if bursts:                                     # grésillements restants : signalés avec leur instant, puis effacés
        print("   ⚠️ grésillement(s) dans la voix, effacé(s) : " + ", ".join(f"{a:.1f}-{b:.1f} s" for a, b in bursts))
        for a, b in bursts:
            i, j = int(a * SR), int(b * SR)
            raw[i:j] = 0
            f = min(int(0.01 * SR), i, len(raw) - j)
            if f:
                raw[i - f:i] *= np.linspace(1, 0, f); raw[j:j + f] *= np.linspace(0, 1, f)
    final = polish(raw)
    for a, b, x in archive_spans:                   # la vraie voix, telle qu'enregistrée, par-dessus le souffle de pièce
        b = min(b, len(final)); final[a:b] = np.clip(final[a:b] + x[:b - a], -0.99, 0.99)
    _write(out / "voice.wav", final)
    timing = {"duration": round(t, 3), "lines": lines}
    (out / "timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"   voix : {len(lines)} phrases, {t:.1f} s")
    return timing


def room_tone(n: int, db: float = ROOM_TONE_DB, seed: int = 11) -> np.ndarray:
    """Souffle de pièce : bruit rose très bas, qui respire à peine. Un enregistrement humain n'est jamais à zéro."""
    rng = np.random.default_rng(seed)
    white = rng.normal(0, 1, n + 4096)
    spec = np.fft.rfft(white)
    f = np.arange(len(spec)); f[0] = 1
    pink = np.fft.irfft(spec / np.sqrt(f), n + 4096)[:n]
    pink /= np.sqrt(np.mean(pink ** 2)) + 1e-12
    breathe = 1 + 0.15 * np.sin(2 * np.pi * 0.07 * np.arange(n) / SR)
    return (pink * breathe * 10 ** (db / 20)).astype(np.float32)


# Chaîne « voix radio », la même sur toute la narration : grave parasite coupé, un peu de corps, compression douce,
# brillance légère. Discrète : elle rapproche la voix d'un enregistrement au micro, sans effet audible.
POLISH = ("highpass=f=70,equalizer=f=180:t=q:w=1:g=1.5,equalizer=f=3200:t=q:w=1.2:g=1.2,"
          "acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=1.5")


def polish(x: np.ndarray) -> np.ndarray:
    """Voix finie : traitement radio puis souffle de pièce sous tout (silences compris)."""
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", POLISH, "-f", "s16le", "-"],
                       input=(np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes(), capture_output=True, check=True)
    y = np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768
    y = y[: len(x)] if len(y) >= len(x) else np.pad(y, (0, len(x) - len(y)))
    return np.clip(y + room_tone(len(y)), -0.99, 0.99)


def _tempo(x: np.ndarray, factor: float) -> np.ndarray:
    """Ralentit (<1) ou accélère (>1) sans changer la hauteur (ffmpeg atempo)."""
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", f"atempo={factor}", "-f", "s16le", "-"],
                       input=(np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768
