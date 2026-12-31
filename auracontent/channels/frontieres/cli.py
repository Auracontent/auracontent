"""Short d'archives, de plan.json à la vidéo finale.

    uv run python -m auracontent.channels.frontieres.cli <épisode> fetch     # archives Commons -> img/
    uv run python -m auracontent.channels.frontieres.cli <épisode> voice     # voix Gemini dirigée -> voice/
    uv run python -m auracontent.channels.frontieres.cli <épisode> stills    # planche de contrôle -> stills.jpg
    uv run python -m auracontent.channels.frontieres.cli <épisode> render    # vidéo -> out/<slug>.mp4
    uv run python -m auracontent.channels.frontieres.cli <épisode> all       # fetch + voice + stills + render
    uv run python -m auracontent.channels.frontieres.cli <épisode> upload    # vidéo + légende -> Hugging Face (publisher)
    uv run python -m auracontent.channels.frontieres.cli <épisode> retirer   # retire le dépôt (et ses Shorts), efface la voix

<épisode> est un dossier contenant plan.json (voir docs/frontieres.md et episodes/frontieres/_exemple/).
"""
from __future__ import annotations

import argparse
import json
import time
import os
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

from . import commons, depth, lint, score, voice
from .frames import Renderer
from .timeline import FPS, load


def _render_part(args):
    episode, a, b, path = args
    tl = load(Path(episode)); r = Renderer(Path(episode), tl)
    w, h = r.size                              # taille du format de l'épisode (Short 1080x1920, long 1920x1080) :
    crf = "18" if r.fmt == "short" else "21"   # jamais celle connue au chargement du module (pilote long du 12/12)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", crf,
                          "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for fi in range(a, min(b, tl.nframes)):
        fr = r.frame(fi)
        if fr.shape[:2] != (h, w):
            raise RuntimeError(f"image {fi} de {fr.shape[1]}x{fr.shape[0]} au lieu de {w}x{h}")
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError(f"ffmpeg a échoué sur {path}")
    return path


def prepare_depth(r: Renderer) -> None:
    """Cartes de profondeur des archives qui ont du relief (1er plan, `fx.depth`), calculées une fois avant le rendu."""
    keys = sorted({s["image"] for s in r.shots if s.get("image") and r.depth_strength(s) > 0})
    depth.estimate([r.ep / "img" / f"{k}.jpg" for k in keys])
    ok = [k for k in keys if depth.path_for(r.ep / "img" / f"{k}.jpg").exists()]
    print(f"   relief : {len(ok)}/{len(keys)} archive(s) avec carte de profondeur ({', '.join(ok) or 'aucune'})")


TICS_SINCE = "2026-12-12"   # les épisodes plus anciens (rendus à nouveau) ne sont pas contrôlés sur les tics


def _history(ep: Path) -> list[dict] | None:
    """Plans des épisodes précédents (dossiers datés avant celui-ci), pour repérer les tics d'écriture."""
    essai = ep.parent.name == "essais"               # essai : comparé à tous les épisodes de la chaîne
    if not essai and (not re.match(r"\d{4}-\d{2}-\d{2}-", ep.name) or ep.name[:10] < TICS_SINCE):
        return None
    root = ep.parent.parent if essai else ep.parent
    out = []
    for d in sorted(root.glob("[0-9][0-9][0-9][0-9]-*/")):
        if (essai or d.name < ep.name) and (d / "plan.json").exists():
            try:
                out.append(json.loads((d / "plan.json").read_text()))
            except (OSError, ValueError):
                pass
    return out


def _date(ep: Path) -> str | None:
    """Date du dossier (AAAA-MM-JJ-…) : les règles d'écriture du 21/12 ne s'appliquent qu'aux épisodes datés après
    (lint.LONG_RULES_SINCE) ; un essai sans date les suit toujours."""
    return ep.name[:10] if re.match(r"\d{4}-\d{2}-\d{2}-", ep.name) else None


IMAGES_A_VERIFIER, IMAGES_ESSAIS = "images_a_verifier.json", 3   # contrôle image / voix en attente (concordance.py)
NETTETE_SINCE = "2026-12-24"   # épisodes datés de ce jour ou après : archives trop petites refusées
NETTETE_MIN = {"long": (1200, 1600), "short": (900, 1200)}   # (refus, avertissement) : plus grand côté en pixels


def sharpness(r: Renderer, warnings: list[str]) -> list[str]:
    """Qualité d'image (23/12/2026, demande du créateur : « miser sur la qualité ») : une archive dont le plus grand
    côté est sous le seuil devient floue à l'écran (1920 px de large en 16:9, et le mouvement zoome encore).
    Plans `cadre: entier` (objet montré en entier sur fond) et reconstitutions générées exceptés."""
    d = _date(r.ep)
    if not d or d < NETTETE_SINCE:
        return []
    from PIL import Image
    lo, hi = NETTETE_MIN["long" if r.fmt == "long" else "short"]
    bad = []
    for key in sorted({s.get("image") for s in r.shots if s.get("image") and s.get("type", "image") == "image"
                       and s.get("cadre") != "entier"}):
        f = next(iter(sorted((r.ep / "img").glob(f"{key}.*"))), None)
        if f is None or f.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"):
            continue
        try:
            side = max(Image.open(f).size)
        except OSError:
            continue
        if side < lo:
            bad.append(f"{key} ({side} px)")
        elif side < hi:
            warnings.append(f"[nettete] {key} : {side} px de large au plus, limite pour un plan plein écran")
    return [f"[nettete] archives trop petites (moins de {lo} px), floues à l'écran : " + ", ".join(bad)
            + " ; prends une version plus grande (autre fichier Commons, musée en haute définition) ou montre-les "
              "en entier (\"cadre\": \"entier\")"] if bad else []


def check_plan(r: Renderer) -> None:
    """Règles éditoriales (lint.py) : les avertissements s'affichent, les erreurs bloquent la planche."""
    errors, warnings = lint.check(r.plan, r.shots, _history(r.ep), _date(r.ep))
    if r.plan.get("format") == "long" and r.plan.get("shorts"):   # passages choisis pour les Shorts (shorts.py)
        from . import shorts as _shorts
        errors += [f"[shorts] {m}" for m in _shorts.problems(r.plan, r.tl)]
    if r.plan.get("varie"):
        from . import documentaire as _doc
        ok = r.plan.get("lint_ok") or {}
        _doc.controler_plaques(r.plan, r.shots, r.tl, lambda k, m: k in ok or errors.append(f"[{k}] {m}"))
    errors += sharpness(r, warnings)
    if any(s.get("type") == "table" for s in r.shots):
        from . import scenes
        errors += [f"[nettete] {m}" for m in scenes.nettete(r.shots, lambda k: r.img(k).shape[1::-1] if k else None, r.fmt == "short")]
    for w in warnings:
        print(f"   ⚠️ {w}")
    if errors:
        raise SystemExit("plan.json ne respecte pas les règles de la chaîne (docs/frontieres.md) :\n"
                         + "\n".join(f"   ❌ {e}" for e in errors)
                         + "\nCorrige plan.json et relance stills (exception justifiée : \"lint_ok\": {\"<règle>\": \"raison\"}).")


def stills(episode: Path) -> Path:
    tl = load(episode); r = Renderer(episode, tl)
    check_plan(r)
    if r.fmt == "long":
        # format long : ~100 archives, le relief coûterait des dizaines de minutes ; la planche se juge à plat,
        # le relief est calculé au rendu (le pilote du 12/12 s'est arrêté pendant cette étape)
        print("   format long : planche sans relief (calculé au rendu)")
    else:
        prepare_depth(r)
    ts = [1.5] + [(s["t0"] + min(s["t1"], tl.dur)) / 2 for s in r.shots] + [x[1] + 0.3 for x in r.stamps] + [tl.dur - 1]
    ts = sorted(min(tl.dur - 0.05, x) for x in ts)
    tw, th = (270, 480) if r.fmt == "short" else (384, 216)
    cols = 8 if r.fmt == "short" else 6
    ims = [Image.fromarray(r.frame(int(t * FPS))).resize((tw, th)) for t in ts]
    sheet = Image.new("RGB", (tw * cols, th * ((len(ims) + cols - 1) // cols)))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    out = episode / "stills.jpg"; sheet.save(out, quality=82)
    (episode / "stills_times.json").write_text(json.dumps([round(t, 2) for t in ts]))
    print(f"   planche : {out} ({len(ims)} images, temps dans stills_times.json)")
    if r.plan.get("miniature_style"):     # la miniature se juge avec la planche (30/12/2026 : elle n'était rendue qu'à l'upload)
        print(f"   miniature : {r.cover(episode / 'miniature.jpg')} : regarde-la (Read), comme la planche")
        for a in getattr(r, "alertes_miniature", []):
            print(f"   ❌ [miniature] {a}, puis relance stills")
    # l'image montre-t-elle ce que dit la voix ? (concordance.py, 23/12/2026)
    from . import concordance
    attente = episode / IMAGES_A_VERIFIER
    try:
        errs, warns = concordance.check(r, tl, lambda t: Image.fromarray(r.frame(int(t * FPS))).resize((tw * 2, th * 2)),
                                        _date(r.ep))
    except concordance.Incomplet as e:              # contrôle obligatoire des épisodes longs : on attend, on ne passe pas
        essais = 1 + (json.loads(attente.read_text()).get("essais", 0) if attente.exists() else 0)
        if essais >= IMAGES_ESSAIS:
            attente.unlink(missing_ok=True)
            raise SystemExit(f"{e}\n   ❌ [concordance] Gemini n'a pas répondu en {essais} lancements. Réalisateur : regarde toi-même "
                             "(Read sur stills.jpg et les archives) chaque plan sans réponse de concordance.json, et remplis "
                             "\"accord\" (oui, partiel, non), \"vu\" et \"par\": \"realisateur\", honnêtement, sans toucher à \"dit\" "
                             "ni \"cle\" ; change les images « non », puis relance stills.") from e
        attente.write_text(json.dumps({"essais": essais, "manquants": len(e.manquants), "plans": e.total}))
        raise
    attente.unlink(missing_ok=True)
    for w in warns:
        print(f"   ⚠️ {w}")
    if errs:
        raise SystemExit("La planche est faite, mais l'image ne suit pas la voix :\n" + "\n".join(f"   ❌ {e}" for e in errs)
                         + "\nCorrige plan.json et relance stills (exception justifiée : \"lint_ok\": {\"concordance\": \"raison\"}).")
    return out


def render(episode: Path, workers: int | None = None) -> Path:
    tl = load(episode); r = Renderer(episode, tl)
    if r.fmt == "short" and tl.dur > lint.SHORT_MAX_SECONDS:      # jamais de Short de plus de 3 min (YouTube)
        raise SystemExit(f"Short de {tl.dur:.0f} s : maximum {lint.SHORT_MAX_SECONDS:.0f} s pour rester un Short "
                         "(au-delà de 3 min, YouTube en fait une vidéo normale). Coupe des phrases et relis la voix.")
    prepare_depth(r)          # déjà faites par `stills` en général : seules les cartes manquantes sont calculées
    work = episode / "build"; work.mkdir(exist_ok=True)
    mix = score.build(episode, tl, [s["t0"] for s in r.shots], [x[1] for x in r.stamps], r.swooshes())
    workers = workers or max(1, min(4, (os.cpu_count() or 2)))
    n = tl.nframes; q = (n + workers - 1) // workers
    jobs = [(str(episode), i * q, (i + 1) * q, str(work / f"part{i}.mp4")) for i in range(workers)]
    with ProcessPoolExecutor(workers) as ex:
        parts = list(ex.map(_render_part, jobs))
    (work / "parts.txt").write_text("".join(f"file '{Path(p).name}'\n" for p in parts))
    slug = re.sub(r"[^\w-]+", "-", tl.plan.get("slug") or episode.name).strip("-")
    out = episode / "out"; out.mkdir(exist_ok=True); final = out / f"{slug}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "parts.txt"), "-i", str(mix),
                    "-map", "0:v", "-map", "1:a", "-af", "apad", "-t", f"{n / FPS:.3f}", "-c:v", "libx264", "-preset", "slow",
                    "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)],
                   check=True)
    frames = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries",
                             "stream=nb_read_packets", "-of", "csv=p=0", str(final)], capture_output=True, text=True).stdout.strip()
    if not frames.isdigit() or abs(int(frames) - n) > 2:
        raise RuntimeError(f"vidéo incomplète : {frames} images sur {n}")
    for p in parts:
        Path(p).unlink(missing_ok=True)
    print(f"   vidéo : {final} ({tl.dur:.1f} s, {frames} images)")
    if r.fmt == "long":
        write_subtitles(tl, final.with_suffix(".srt"))
        write_chapters(r, tl, out / "chapitres.txt")
    return final


def _ts(x: float, srt: bool = True) -> str:
    h, rem = divmod(max(0.0, x), 3600); m, s = divmod(rem, 60)
    if srt:
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)) % 1000:03d}"
    return f"{int(h)}:{int(m):02d}:{int(s):02d}" if h else f"{int(m)}:{int(s):02d}"


def subtitle_cues(tl, max_chars: int = 84) -> list[tuple[float, float, str]]:
    """Sous-titres pour YouTube (fichier .srt, pas incrustés) : une phrase par sous-titre ; une phrase trop longue
    (plus de ~2 lignes) est coupée en morceaux ÉQUILIBRÉS, de préférence après une ponctuation, jamais en laissant
    un mot seul affiché une fraction de seconde (« palais. » 0,3 s sur le pilote du 12/12). Le temps est partagé au
    prorata des caractères."""
    import math
    cues = []
    for a, b, text in tl.lines:
        words = text.split()
        n = max(1, math.ceil(len(text) / max_chars))
        chunks = [text] if n == 1 else _balanced(words, n)
        total = sum(len(c) for c in chunks) or 1; t0 = a
        for c in chunks:
            t1 = t0 + (b - a) * len(c) / total
            cues.append((t0, t1, c)); t0 = t1
    return cues


def _balanced(words: list[str], n: int) -> list[str]:
    """Coupe une phrase en n morceaux de longueurs proches ; une coupure après une virgule, un point ou deux-points
    est préférée si elle ne déséquilibre pas trop."""
    target = len(" ".join(words)) / n
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        left = n - len(chunks) - 1
        if left == 0 or i == len(words) - 1:
            continue
        cl = len(" ".join(cur))
        nxt = len(" ".join(cur + [words[i + 1]]))
        punct = w[-1] in ",;:.!?»"
        if (punct and cl >= 0.7 * target) or (abs(cl - target) <= abs(nxt - target) and cl >= 0.5 * target):
            chunks.append(" ".join(cur)); cur = []
    chunks.append(" ".join(cur))
    return chunks


def write_subtitles(tl, path: Path) -> Path:
    body = "".join(f"{i}\n{_ts(a)} --> {_ts(b)}\n{txt}\n\n" for i, (a, b, txt) in enumerate(subtitle_cues(tl), 1))
    path.write_text(body, encoding="utf-8")
    print(f"   sous-titres YouTube : {path.name}")
    return path


def write_chapters(r: Renderer, tl, path: Path) -> Path:
    """Repères YouTube (à coller dans la description ; rien ne s'affiche dans la vidéo) : les phrases marquées
    `"repere": "titre"` (et d'anciens cartons `"chapitre": true`), le premier à 0:00."""
    chaps = [(s["t0"], s.get("title") or s.get("sub") or "Chapitre") for s in r.shots
             if s.get("type") == "card" and s.get("chapitre")]
    for (a, _, _), ln in zip(tl.lines, tl.plan.get("lines", [])):
        if isinstance(ln.get("repere"), str) and ln["repere"].strip():
            chaps.append((a, ln["repere"].strip()))
    chaps.sort()
    if not chaps or chaps[0][0] > 0.5:
        chaps.insert(0, (0.0, tl.plan.get("intro_title", "Introduction")))
    path.write_text("".join(f"{_ts(t, srt=False)} {title.capitalize() if title.isupper() else title}\n"
                            for t, title in chaps), encoding="utf-8")
    print(f"   chapitres YouTube : {path.name} ({len(chaps)})")
    return path


def upload(episode: Path, channel: str) -> str:
    from auracontent.channels.config import load_channel_config
    from auracontent.services.publishing.caption import apply_hashtag_rules
    from auracontent.services.publishing.hf_storage import upload_video

    plan = json.loads((episode / "plan.json").read_text(encoding="utf-8"))
    videos = sorted((episode / "out").glob("*.mp4"))
    if not videos:
        raise RuntimeError("aucune vidéo dans out/ : lancer render d'abord")
    cfg = load_channel_config(channel).get("publish", {})
    if plan.get("format") == "long":                 # description YouTube complète : chapitres, sources, crédits
        from . import description
        caption = description.build(episode, cfg.get("fallback_hashtags", ""))
    else:
        caption = plan.get("caption") or f"{plan.get('title', '')} {cfg.get('fallback_hashtags', '')}".strip()
    caption = apply_hashtag_rules(caption, cfg.get("brand_hashtag"), cfg.get("banned_hashtags", ()))
    if plan.get("format") != "long":                # Short : sources et crédits sous la légende (30/12/2026)
        from . import description
        caption = description.build_short(episode, caption)
    title = plan.get("title") or episode.name
    cover = None
    try:                     # miniature personnalisée, posée sur YouTube après le traitement (youtube_thumbs.py)
        vue = episode / "miniature.jpg"         # celle que le réalisateur a regardée : jamais un nouveau tirage de l'IA
        if plan.get("miniature_style") and vue.exists():
            cover = str(vue)
        else:
            tl = load(episode); cover = str(Renderer(episode, tl).cover(episode / "out" / "cover.jpg"))
        print(f"   miniature : {cover}")
    except Exception as e:   # noqa: BLE001 : jamais bloquant, la vidéo part sans miniature
        print(f"   ⚠️ miniature impossible ({type(e).__name__}: {str(e)[:120]})")
    return upload_video(str(videos[-1]), title, cfg["hf_repo"], cfg.get("hf_folder", channel), caption, title=title,
                        cover=cover, playlist=playlist_of(plan, cfg), comment=plan.get("commentaire"))


def playlist_of(plan: dict, cfg: dict) -> str:
    """Playlist YouTube de l'épisode (23/12/2026) : un épisode long d'une série va dans la playlist de la série
    (« Le Mali, du Mandé à l'empire »), sinon chacun dans sa collection (« Souverains », « Ce que disent les
    sources »…, docs/frontieres.md, Positionnement) ; sans collection : la playlist par défaut de la chaîne."""
    serie = (plan.get("serie") or {}).get("nom")
    if plan.get("format") == "long" and serie:
        return str(serie)
    return str(plan.get("collection") or cfg.get("playlist_defaut") or "")


VOIX_FILES = ("voice.wav", "timing.json", "words.json", "words_raw.json", "moteur.json", "incomplet.json")


def withdraw(episode: Path, garder_voix: bool = False) -> None:
    """Refaire un épisode déposé mais raté (voix fausse, Soumaoro du 14/12) : retire de Hugging Face la vidéo et ses
    Shorts pas encore publiés, efface leurs dossiers de Shorts, la voix (blocs compris), la planche et le rendu. Le
    plan et les archives restent : la reprise relit la voix, refait planche, montage, dépôt et Shorts. Refusé si la
    vidéo longue est déjà publiée (on ne remplace pas une vidéo en ligne)."""
    import shutil
    from auracontent.channels.config import load_channel_config
    from auracontent.services.publishing.hf_storage import is_published, withdraw_video

    def repo(channel: str) -> str:
        return load_channel_config(channel)["publish"]["hf_repo"]

    pub = episode / "publication.json"
    if pub.exists():
        path = json.loads(pub.read_text(encoding="utf-8"))["hf"]
        if is_published(repo("frontieres"), path):
            raise SystemExit(f"{path} est déjà publiée sur YouTube : on ne la remplace pas. Rien n'a été retiré.")
        withdraw_video(repo("frontieres"), path)
        pub.unlink()
    for d in sorted(episode.parent.parent.glob(f"shorts/{episode.name}-short-*")):
        sp = d / "publication.json"
        if sp.exists():
            sh = json.loads(sp.read_text(encoding="utf-8"))["hf"]
            if is_published(repo("frontieres_shorts"), sh):
                print(f"   Short déjà publié, gardé : {d.name}")
                continue
            withdraw_video(repo("frontieres_shorts"), sh)
        shutil.rmtree(d)
        print(f"   Short effacé : {d.name}")
    v = episode / "voice"
    if garder_voix:          # refaire les images seulement (23/12/2026) : la voix lue reste, planche et rendu s'effacent
        shutil.rmtree(episode / "out", ignore_errors=True)
        for f in ("stills.jpg", "stills_times.json"):
            (episode / f).unlink(missing_ok=True)
        print(f"   {episode.name} : dépôt, planche et rendu effacés ; la voix et le plan restent")
        return
    for f in VOIX_FILES:
        (v / f).unlink(missing_ok=True)
    for g in list(v.glob("gemini_*.wav")):
        g.unlink()
    shutil.rmtree(v / "blocs", ignore_errors=True)
    shutil.rmtree(episode / "out", ignore_errors=True)
    for f in ("stills.jpg", "stills_times.json"):
        (episode / f).unlink(missing_ok=True)
    print(f"   {episode.name} : voix, planche et rendu effacés ; le plan et les archives restent")


CHARTE_DEPUIS = "20261225"   # vidéos déposées à partir de ce jour : miniature déjà au style « documentaire »


def _cle_miniature(plan: dict) -> str | None:
    return plan.get("miniature_image") or next(
        (s["image"] for s in plan.get("shots", []) if s.get("image") in (plan.get("images") or {})
         and s.get("type", "image") in ("image", "citation")), None)


def _leger(ep: Path, plan: dict, key: str, tmp: Path) -> None:
    """Dans `tmp`, l'épisode réduit à sa miniature : un plan, les seules archives qu'elle montre, un minutage (faux si besoin)."""
    import shutil
    (tmp / "voice").mkdir(parents=True)
    lines = [{k: v for k, v in ln.items() if k != "parole"} for ln in plan.get("lines") or [{"text": "Essai."}]]
    if (ep / "voice" / "timing.json").exists():
        shutil.copy(ep / "voice" / "timing.json", tmp / "voice" / "timing.json")
    else:                                # minutage perdu (Mandela, 24/12/2026) ou pas encore de voix : inutile pour une image
        (tmp / "voice" / "timing.json").write_text(json.dumps({"duration": 3.0 * len(lines), "lines": [
            {"t0": 3.0 * i, "t1": 3.0 * i + 2.8, "text": ln.get("text", "")} for i, ln in enumerate(lines)]}))
    first = next((s for s in plan.get("shots", []) if s.get("image") == key), {})
    vues = dict.fromkeys((key, plan.get("miniature_fond"), *(plan.get("miniature_images") or []), *(plan.get("miniature_photos") or []),
                          *(c.get("image") for c in plan.get("miniature_calques") or [])))
    light = {k: v for k, v in plan.items() if k not in ("films", "reconstitutions", "paroles", "shots", "images")}
    light["images"] = {k: plan["images"][k] for k in vues if k in (plan.get("images") or {})}
    light["reconstitutions"] = {k: plan["reconstitutions"][k] for k in vues if k in (plan.get("reconstitutions") or {})}
    light["lines"] = lines
    light["shots"] = [{"from": 0, "to": "fin", "image": key, "keys": first.get("keys") or [[0, 0.5, 0.45, 0.75], [1, 0.5, 0.45, 0.7]]}]
    (tmp / "plan.json").write_text(json.dumps(light, ensure_ascii=False), encoding="utf-8")


def essai_miniature(ep: Path, out: Path, change: dict | None = None) -> tuple[Path, list[str]]:
    """Essaie la miniature d'un épisode, sans voix, sans montage et sans rien publier ; `change` remplace des champs du plan
    (texte, image IA…). Rend l'image et ce qui ne va pas. Lancement : miniature.yml, ou `cli <épisode> miniature`."""
    import tempfile
    from . import miniatures
    plan = {**json.loads((ep / "plan.json").read_text(encoding="utf-8")), **(change or {})}
    if change and len(str(plan.get("miniature_date") or "")) > 12:       # ancien bandeau « 1886 • NAMIBIE » : hors du nouveau style
        plan["miniature_date"] = ""
    key = _cle_miniature(plan)
    if not key:
        raise SystemExit("aucune archive pour la miniature : \"miniature_image\"")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / ep.name; _leger(ep, plan, key, tmp); commons.fetch(tmp)
        r = Renderer(tmp, load(tmp)); r.cover(out)
    pb = [m for m in miniatures.problemes(plan) if "miniature_idee" not in m] if plan.get("miniature_style") else []
    return out, pb + getattr(r, "alertes_miniature", [])


def rattraper_miniatures(root: Path, max_n: int = 25, budget_s: float = 660.0) -> int:
    """Miniatures des épisodes déjà déposés sans miniature (avant le 23/12/2026, ou miniature ratée à l'upload) :
    seule l'image d'ouverture est retéléchargée (dans un dossier temporaire, rien n'est versionné), la miniature est
    rendue comme à l'upload et déposée à côté de la vidéo sur Hugging Face ; publisher.yml la pose ensuite sur
    YouTube. La présence du .jpg sur Hugging Face sert de marqueur : chaque épisode n'est traité qu'une fois.
    Style « documentaire » : une miniature d'avant (pas de `.documentaire` à côté) est refaite une fois et reposée sur YouTube
    (son `.miniature` est retiré)."""
    import shutil
    import tempfile
    from huggingface_hub import HfApi
    from auracontent.channels.config import load_channel_config
    from auracontent.services.publishing.hf_storage import _upload_with_retry
    api = HfApi(token=__import__("os").getenv("HF_TOKEN"))
    files: dict[str, set] = {}
    done = 0
    t_start = time.monotonic()
    for pubf in sorted(root.glob("**/publication.json"), reverse=True):
        # 23/12/2026 : le rattrapage avait pris les 40 min du publisher (archives retéléchargées une à une) et la pose
        # des miniatures sur YouTube n'avait pas tourné ; au plus `budget_s` secondes par passage, la suite demain
        if time.monotonic() - t_start > budget_s:
            print(f"   ⏸️ temps du rattrapage écoulé ({budget_s / 60:.0f} min) : la suite au prochain passage"); break
        ep = pubf.parent
        try:
            pub = json.loads(pubf.read_text(encoding="utf-8")); plan = json.loads((ep / "plan.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        hf = pub.get("hf") or ""
        if not hf.endswith(".mp4"):
            continue
        channel = "frontieres_shorts" if hf.startswith("frontieres-shorts/") else "frontieres"
        repo = load_channel_config(channel)["publish"]["hf_repo"]
        if repo not in files:
            files[repo] = set(api.list_repo_files(repo_id=repo, repo_type="dataset"))
        jpg = hf.removesuffix(".mp4") + ".jpg"
        mark = hf.removesuffix(".mp4") + ".documentaire"
        # style « documentaire » (24/12/2026) : les miniatures d'avant sont refaites une fois, avec le marqueur
        # `.documentaire` ; celles d'après le sont déjà
        old_style = hf.rsplit("/", 1)[-1][:8] < CHARTE_DEPUIS and mark not in files[repo]
        if hf not in files[repo] or (jpg in files[repo] and not old_style):
            continue
        key = _cle_miniature(plan)
        if not key:
            print(f"   ⏭️ {ep.name} : aucune archive pour la miniature"); continue
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / ep.name
            _leger(ep, plan, key, tmp)
            try:
                commons.fetch(tmp)
                cover = Renderer(tmp, load(tmp)).cover(tmp / "out" / "cover.jpg")
                _upload_with_retry(api, str(cover), jpg, repo, f"Add cover for: {ep.name}")
                _upload_with_retry(api, CHARTE_DEPUIS.encode(), mark, repo, f"Cover charte: {ep.name}")
                done_mark = hf.removesuffix(".mp4") + ".miniature"
                if done_mark in files[repo]:      # miniature déjà posée sur YouTube : publisher.yml reposera la nouvelle
                    api.delete_file(done_mark, repo_id=repo, repo_type="dataset", commit_message=f"Repose cover: {ep.name}")
                print(f"   🖼️ {ep.name} : miniature déposée ({jpg})"); done += 1
            except Exception as e:   # noqa: BLE001 : un épisode raté n'empêche pas les autres
                print(f"   ⚠️ {ep.name} : miniature impossible ({type(e).__name__}: {str(e)[:120]})")
        if done >= max_n:
            break
    return done


VOIX_INCOMPLETE = 75   # code de sortie : voix à finir au prochain lancement (le workflow ne monte pas, sans erreur)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode", type=Path)
    ap.add_argument("step", choices=["fetch", "voice", "stills", "render", "all", "upload", "shorts", "retirer",
                                     "miniatures", "miniature"])
    ap.add_argument("--texte", default="", help="miniature : essaie un autre texte, lignes séparées par /")
    ap.add_argument("--ia", default="", help="miniature : essaie une image créée par IA (description en anglais)")
    ap.add_argument("--seed", type=int, default=1, help="miniature : un autre tirage de l'image IA")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--garder-voix", action="store_true", help="retirer : garde la voix (refaire les images seulement)")
    ap.add_argument("--channel", default="frontieres", help="chaîne dont la section publish sert à l'upload")
    a = ap.parse_args(argv)
    ep = a.episode.resolve()
    if a.step == "miniatures":                       # `cli episodes/frontieres miniatures` : rattrapage des miniatures
        print(f"   {rattraper_miniatures(ep)} miniature(s) rattrapée(s)")
        return 0
    if not (ep / "plan.json").exists():
        print(f"plan.json introuvable dans {ep}", file=sys.stderr); return 2
    if a.step == "miniature":                        # essai : rien n'est publié
        lignes = [x.strip() for x in a.texte.split("/") if x.strip()]
        ch: dict = {"miniature": lignes, "miniature_couleurs": None, "miniature_accent": ""} if lignes else {}
        if a.ia.strip():                             # l'image IA en plein cadre, le texte dessus
            plan = json.loads((ep / "plan.json").read_text(encoding="utf-8")); long = plan.get("format") == "long"
            ch |= {"miniature_style": "libre", "miniature_ia": {"essai": {"prompt": a.ia, "seed": a.seed, "format": "paysage" if long else "portrait"}},
                   "miniature_calques": [{"image": "essai", "plein": True, "ombre": 0.1}],
                   "miniature": lignes or plan.get("miniature") or [plan.get("title", "")],
                   "miniature_couleurs": ["blanc", "bande", "or"][:len(lignes)] if len(lignes) > 1 else None}
        out, pb = essai_miniature(ep, ep / "build" / "essai-miniature.jpg", ch)
        print(f"   essai : {out}" + "".join(f"\n   ⚠️ {m}" for m in pb))
        return 0
    steps = ["fetch", "voice", "stills", "render"] if a.step == "all" else [a.step]
    for s in steps:
        print(f"▶ {s}")
        if s == "fetch":
            commons.fetch(ep)
        elif s == "voice":
            errs = lint.text_errors(json.loads((ep / "plan.json").read_text(encoding="utf-8")), _history(ep), _date(ep))
            if errs:                                # avant Gemini : une voix refusée ensuite gâche le quota du jour
                raise SystemExit("texte refusé avant la voix (docs/frontieres.md) :\n" + "\n".join(f"   ❌ {e}" for e in errs)
                                 + "\nCorrige les phrases de plan.json et relance voice.")
            try:
                voice.build(ep)
                (ep / "voice" / "incomplet.json").unlink(missing_ok=True)
            except voice.VoixIncomplete as e:       # format long lu sur plusieurs jours : rien d'anormal
                (ep / "voice" / "incomplet.json").write_text(json.dumps({"blocs_lus": e.done, "blocs": e.total}))
                print(f"   ⏸️ {e}")
                return VOIX_INCOMPLETE
        elif s == "stills":
            from .concordance import Incomplet
            try:
                stills(ep)
            except Incomplet as e:                  # quota Gemini : même code que la voix à finir
                print(f"   ⏸️ {e}")
                return VOIX_INCOMPLETE
        elif s == "shorts":                          # Shorts tirés de l'épisode long (shorts.py)
            from . import shorts as _shorts
            for d in _shorts.make(ep):
                print(f"   ▶ {d}")
        elif s == "retirer":
            withdraw(ep, a.garder_voix)
        elif s == "upload":
            path = upload(ep, a.channel)
            (ep / "publication.json").write_text(json.dumps(    # marqueur : l'épisode est déposé, à publier
                {"hf": path, "date": __import__("datetime").date.today().isoformat()}, ensure_ascii=False))
        else:
            render(ep, a.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
