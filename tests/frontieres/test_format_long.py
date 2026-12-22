"""Format long d'« Avant les Frontières » : mise en page 16:9, règles, voix par blocs, sous-titres et chapitres."""
from pathlib import Path

import pytest

from auracontent.channels.frontieres import cli, frames, lint, timeline, voice


@pytest.fixture(autouse=True)
def _short_after():
    yield
    frames.configure("short")                    # le format est global au module : on revient au Short


def test_mise_en_page_par_format():
    assert frames.configure("long")["W"] == 1920 and frames.H == 1080 and frames.L["CAPTIONS"] is False
    assert frames.configure("short")["W"] == 1080 and frames.H == 1920 and frames.L["CAPTIONS"] is True
    with pytest.raises(ValueError):
        frames.configure("carre")


def _plan(words_per_line=10, n_lines=150, chapters=3):
    lines = [{"text": " ".join(["mot"] * (words_per_line - 1)) + " fin."} for _ in range(n_lines)]
    lines[2] = {"text": "Comment ce roi a-t-il pu tenir aussi longtemps ?"}    # l'enjeu en question, tôt (21/12)
    for k in range(chapters):
        lines[k * (n_lines // chapters)]["chapitre"] = True
    return {"format": "long", "title": "Le roi requin d'Abomey et ses trésors", "lines": lines,
            "rarete": {"recherche": "roi requin Abomey", "verdict": "rare", "angle": "le retour des trésors"}}


def _shots(cards=0, with_map=True):
    shots = [{"type": "image", "image": "a", "keys": [[0, .5, .5, .6]], "t0": 0, "t1": 20}]
    if with_map:
        shots.append({"type": "map", "t0": 20, "t1": 28})
    shots += [{"type": "card", "chapitre": True, "t0": 30 + 10 * k, "t1": 33 + 10 * k} for k in range(cards)]
    return shots


def test_regles_du_format_long():
    errors, _ = lint.check(_plan(), _shots(), [])
    assert not [e for e in errors if not e.startswith(("[ressemble]", "[densite]"))]   # 1 500 mots, carte à 20 s, récit continu (densité : test_quotidien.py)
    errors, _ = lint.check(_plan(n_lines=30), _shots(cards=2, with_map=False))
    rules = {e.split("]")[0][1:] for e in errors}
    assert {"longueur", "chapitres"} <= rules and "map" not in rules   # trop court, cartons ; la carte n'est plus obligatoire


def test_videos_qui_ne_se_ressemblent_pas():
    def p(structure, modes=("mineur", "majeur")):
        return {"title": "x", "structure": structure, "lines": [{"text": "Une phrase."}],
                "music": {"sections": [[0, "L1", m, 4.0, 1] for m in modes]}}
    hist = [p("portrait"), p("enquête")]
    assert lint.sameness(p("objet", ("sauta",)), hist) == []
    assert any("déjà prise" in m for m in lint.sameness(p("enquête", ("sauta",)), hist))
    assert any("manquante" in m for m in lint.sameness(p(""), hist))
    assert any("musique" in m for m in lint.sameness(p("objet"), hist))   # mêmes modes que le précédent


def test_musique_change_d_un_episode_a_l_autre():
    from auracontent.channels.frontieres import score
    keys = {score.episode_key({"title": t}) for t in ("Abomey", "Mansa Moussa", "Adoua", "Nzinga", "Zimbabwe", "Kongo")}
    assert len({k[0] for k in keys}) >= 3                       # plusieurs tonalités
    assert score.episode_key({"title": "x", "music": {"tonique": "sol"}})[0] == score.ROOT + 5


def test_voix_par_blocs_coupes_aux_chapitres(monkeypatch):
    monkeypatch.setattr(voice, "BLOCK_WORDS", 380); monkeypatch.setattr(voice, "BLOCK_LINES", 28)
    plan = _plan(words_per_line=12, n_lines=120, chapters=4)
    texts = [ln["text"] for ln in plan["lines"]]
    parts = voice.blocks(plan, texts)
    assert len(parts) > 1 and sum(len(r) for r in parts) == 120
    assert all(sum(len(texts[i].split()) for i in r) <= voice.BLOCK_WORDS + 12 for r in parts)
    starts = {r.start for r in parts}
    assert {k * 30 for k in range(1, 4)} <= starts           # chaque chapitre commence un bloc
    short = {"lines": [{"text": "Une phrase courte."}] * 10}
    assert len(voice.blocks(short, ["Une phrase courte."] * 10)) == 1   # un Short : une seule requête


def test_sous_titres_et_chapitres(tmp_path: Path):
    long_line = "Le roi Béhanzin met le feu à son propre palais et prend le maquis avec ses fidèles, " * 2
    tl = timeline.Timeline(plan={"format": "long"}, lines=[(1.0, 4.0, "Une phrase."), (5.0, 13.0, long_line.strip())],
                           vo_end=13.0)
    cues = cli.subtitle_cues(tl)
    assert cues[0] == (1.0, 4.0, "Une phrase.") and len(cues) >= 3 and all(len(c[2]) <= 84 for c in cues)
    assert cues[-1][1] == pytest.approx(13.0)
    srt = cli.write_subtitles(tl, tmp_path / "x.srt").read_text()
    assert srt.startswith("1\n00:00:01,000 --> 00:00:04,000\nUne phrase.")

    class R:
        shots = [{"type": "card", "chapitre": True, "t0": 65.0, "title": "LE ROI REQUIN"}]
    tl.plan["lines"] = [{"text": "Une phrase."}, {"text": long_line, "repere": "Le palais brûle"}]
    chap = cli.write_chapters(R, tl, tmp_path / "chapitres.txt").read_text().splitlines()
    assert chap == ["0:00 Introduction", "0:05 Le palais brûle", "1:05 Le roi requin"]


def test_extraits_de_journaux():
    plan = {"title": "Le roi requin", "lines": []}

    def j(quote, source="Le Petit Journal, 20 novembre 1892"):
        return [{"type": "journal", "image": "p", "keys": [[0, .5, .5, .8]], "quote": quote, "source": source,
                 "t0": 0, "t1": 5}]
    assert not [e for e in lint.check(plan, j("Le roi refuse de livrer ses armes."))[0] if "[journal]" in e]
    errs = lint.check(plan, j(" ".join(["mot"] * 40)))[0]
    assert any("[journal]" in e and "40 mots" in e for e in errs)
    assert any("source" in e for e in lint.check(plan, j("Le roi refuse.", source="Le Petit Journal"))[0])
    assert any("raciste" in e for e in lint.check(plan, j("Les sauvages du Dahomey résistent."))[0])
    assert any("pas un journal d'époque" in e
               for e in lint.check(plan, j("Le général entre dans Abomey.", "Panneau de l'exposition de Cotonou, 2021"))[0])


def test_page_de_journal_reste_plate():
    r = object.__new__(frames.Renderer); r.shots = []
    assert r.depth_strength({"type": "journal", "fx": {"depth": 1}}) == 0.0


def test_encodage_a_la_taille_du_format(tmp_path: Path):
    """Pilote long du 12/12 : ffmpeg recevait la taille du Short (1080x1920) pour des images 1920x1080 -> vidéo rayée."""
    import json
    import shutil
    import subprocess

    import cv2
    import numpy as np

    root = Path(__file__).resolve().parents[2]
    src = root / "episodes" / "frontieres" / "essais" / "abomey-tresors-royaux"
    ep = tmp_path / "episodes" / "frontieres" / "essais" / "x"
    (ep / "voice").mkdir(parents=True); (ep / "img").mkdir()
    shutil.copy(src / "voice" / "timing.json", ep / "voice" / "timing.json")
    plan = json.loads((src / "plan.json").read_text(encoding="utf-8"))
    for k in plan["images"]:
        cv2.imwrite(str(ep / "img" / f"{k}.jpg"), np.full((600, 800, 3), 120, np.uint8))
    for fmt, size in (("long", "1920,1080"), ("short", "1080,1920")):
        plan["format"] = fmt
        (ep / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
        out = tmp_path / f"{fmt}.mp4"
        cli._render_part((str(ep), 0, 3, str(out)))
        probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "stream=width,height", "-of", "csv=p=0", str(out)], capture_output=True, text=True)
        assert probe.stdout.strip() == size


def test_episode_de_10_minutes_en_4_requetes():
    """Blocs de ~400 mots (~2 min 30) : au-delà, Gemini dérive (Soumaoro, 14/12). Un épisode de ~1 500 mots tient en
    4 requêtes ; si le quota du jour ne suffit pas, la lecture reprend le lendemain (VoixIncomplete)."""
    plan = _plan(words_per_line=20, n_lines=78, chapters=9)          # ~1 560 mots, comme le pilote d'Abomey
    parts = voice.blocks(plan, [ln["text"] for ln in plan["lines"]])
    assert len(parts) <= 4


def test_sous_titres_sans_mot_orphelin():
    """Une phrase longue est coupée en morceaux équilibrés : jamais un mot seul affiché une fraction de seconde."""
    class TL:
        lines = [(0.0, 8.5, "Abomey, novembre 1892. Dans la nuit, le roi Béhanzin fait mettre le feu à son propre palais."),
                 (9.0, 15.0, "Les Fon le fondent vers 1600, sur le plateau d'Abomey, dans le sud de l'actuel Bénin.")]
    cues = cli.subtitle_cues(TL())
    assert all(b - a >= 1.5 and len(t.split()) >= 3 for a, b, t in cues)
    assert " ".join(t for _, _, t in cues[:-1]).startswith("Abomey, novembre 1892.")


def test_ouverture_du_format_long_montre_ce_que_dit_la_voix():
    """Béhanzin (12/12) : statue 5,1 s puis 15 s de cartes pendant l'accroche ; 35 % des spectateurs restaient à 0:31."""
    behanzin = [{"type": "image", "image": "shark", "keys": [[0, .5, .3, .55]], "t0": 0, "t1": 5.1},
                {"type": "map", "t0": 5.1, "t1": 14.25}, {"type": "map", "t0": 14.25, "t1": 20}]
    errors, _ = lint.check(_plan(), behanzin, [])
    assert not [e for e in errors if e.startswith("[ouverture]")]       # la statue se voit assez longtemps
    assert any(e.startswith("[map]") and "après 15 s" in e for e in errors)
    behanzin[0]["t1"] = behanzin[1]["t0"] = 2.0
    assert any(e.startswith("[ouverture]") for e in lint.check(_plan(), behanzin, [])[0])
    errors, _ = lint.check(_plan(), _shots(), [])
    assert not [e for e in errors if e.startswith(("[ouverture]", "[map]"))]


def test_annonce_dans_la_premiere_minute():
    plan = _plan()
    plan["lines"][6] = {"text": "Pour comprendre cette nuit, il faut remonter le temps, et d'abord faire connaissance "
                                "avec le royaume."}
    errors, _ = lint.check(plan, _shots(), [])                     # depuis le 22/12/2026 : une erreur
    assert any(e.startswith("[annonce]") and "phrase 6" in e for e in errors)
    _, warnings = lint.check(plan, _shots(), [], "2026-12-12")     # épisode d'avant : un avertissement, comme avant
    assert any(w.startswith("[annonce]") and "phrase 6" in w for w in warnings)
    plan["lines"][6] = {"text": "Ce royaume s'appelle le Danxomè. Les Français écriront Dahomey."}
    assert not [x for x in sum(lint.check(plan, _shots(), []), []) if x.startswith("[annonce]")]


def test_format_long_une_archive_ne_revient_pas():
    """Soumaoro (16/12) : 29 archives montrées deux fois en 7 min."""
    sh = [{"type": "image", "image": "a", "keys": [[0, .5, .5, .6]], "t0": 0, "t1": 20},
          {"type": "map", "t0": 20, "t1": 28},
          {"type": "image", "image": "b", "keys": [[0, .5, .5, .8]], "t0": 28, "t1": 34},
          {"type": "image", "image": "b", "keys": [[0, .4, .5, .5]], "t0": 34, "t1": 40},    # 2 cadrages qui se suivent : permis
          {"type": "image", "image": "c", "keys": [[0, .5, .5, .8]], "t0": 40, "t1": 300},
          {"type": "image", "image": "a", "keys": [[0, .5, .5, .8]], "t0": 300, "t1": 330}]   # retour sur l'ouverture : permis
    rep = lambda shots: [e for e in lint.check(_plan(), shots, [])[0] if e.startswith("[repetition]")]
    assert rep(sh) == []
    sh.append({"type": "image", "image": "b", "keys": [[0, .5, .5, .8]], "t0": 330, "t1": 340})
    assert len(rep(sh)) == 1 and "« b »" in rep(sh)[0]


def test_ce_qui_retient_le_format_long():
    """21/12/2026 : question avant le 110e mot, pas d'annonce dans la 1re minute, détour et relances signalés ; les
    épisodes datés d'avant gardent les règles d'avant."""
    plan = _plan()
    rules = lambda p, d=None: lint.check(p, _shots(), [], d)
    plan["lines"][2] = {"text": "mot " * 9 + "fin."}
    assert any(e.startswith("[question]") for e in rules(plan)[0])            # aucune question
    plan["lines"][3]["text"] = "Comment ce roi a-t-il pu tenir douze ans ?"
    errors, warnings = rules(plan)
    assert not [e for e in errors if e.startswith(("[question]", "[annonce]"))]
    assert any(w.startswith("[relance]") for w in warnings)                    # 1 500 mots sans autre question
    plan["lines"][6]["text"] = "Pour comprendre cette nuit, il faut remonter le temps."
    assert any(e.startswith("[annonce]") for e in rules(plan)[0])
    assert any(e.startswith("[annonce]") for e in lint.text_errors(plan, [], None))   # vu avant la voix
    plan["lines"][0]["text"] = "À Accra, en 1957, un pays prend le nom d'un empire."
    assert any(w.startswith("[detour]") for w in rules(plan)[1])
    old = rules(plan, "2026-12-20")                                             # Soundiata, en cours : règles d'avant
    assert not [e for e in old[0] if e.startswith(("[question]", "[annonce]"))]
    assert any(w.startswith("[annonce]") for w in old[1])


def test_voix_vivante_seulement_si_demandee():
    plan = {"format": "long", "voice": {"rythme": "vivant"}, "lines": [{"text": "Le roi refuse."}]}
    assert voice.RYTHME_VIVANT in voice.prompt_for(plan, ["Le roi refuse."])[0]
    plan["voice"] = {}                                   # épisode en cours de lecture : même direction qu'avant
    assert voice.RYTHME_VIVANT not in voice.prompt_for(plan, ["Le roi refuse."])[0]


def test_hook_date_au_dessus_du_carton(tmp_path):
    from auracontent.channels.frontieres.frames import Renderer
    from tests.frontieres.test_frontieres import _episode
    ep = _episode(tmp_path, [{"from": 0, "to": "fin", "image": "a", "keys": [[0, .5, .5, 1]]}])
    import json
    plan = json.loads((ep / "plan.json").read_text())
    plan.update(hook=["IL BRÛLE SON PALAIS", "AVANT L'ENNEMI"], hook_date="1892")
    (ep / "plan.json").write_text(json.dumps(plan, ensure_ascii=False))
    r = Renderer(ep, timeline.load(ep))
    top = r.hook_y - r.hook.shape[0] / 2
    assert r.hook.shape[0] > 480 and top >= 240        # la date en plus, et tout dans la bande des miniatures
    assert not [e for e in lint.check(plan, [], [])[0] if e.startswith("[hook]")]
    plan["hook_date"] = "IL Y A LONGTEMPS"
    assert any(e.startswith("[hook]") for e in lint.check(plan, [], [])[0])
