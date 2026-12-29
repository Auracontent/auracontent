"""Paroles d'archives (vraie voix d'une personnalité), carton citation, look sombre et sous-titres en bandeaux."""
import json
import wave

import numpy as np
import pytest

from auracontent.channels.frontieres import lint, paroles, timeline, voice

SR = 24000


def _wav(path, sec, f0=140):
    t = np.arange(int(sec * SR)) / SR
    x = (0.25 * np.sin(2 * np.pi * f0 * t) * (np.sin(2 * np.pi * 3 * t) > 0)).astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())


PAROLE = {"parole": "sel", "start": 12.0, "end": 19.5, "text": "transcription d'origine",
          "traduction": "Je suis venu en personne, témoin du crime commis contre mon peuple.", "doublage": False}
ENTRY = {"file": "File:Selassie 1936.ogg", "qui": "Haïlé Sélassié", "titre": "Empereur d'Éthiopie",
         "quand": "30 juin 1936", "ou": "Société des Nations"}


def _episode(tmp_path, **kw):
    plan = {"lines": [{"text": "Un empereur en exil monte à la tribune, sous les sifflets."}, dict(PAROLE),
                      {"text": "L'Europe regarde ailleurs."}],
            "paroles": {"sel": dict(ENTRY)}, "grade": "sombre", "sous_titres": "bandeaux",
            "shots": [{"from": 0, "to": "L2", "image": "a", "keys": [[0, .5, .5, .6]]},
                      {"from": "L2", "to": "fin", "type": "citation", "image": "a", "text": "Ils ont regardé ailleurs.",
                       "qui": "Haïlé Sélassié", "source": "SDN, 1936"}], **kw}
    (tmp_path / "plan.json").write_text(json.dumps(plan, ensure_ascii=False))
    from PIL import Image
    (tmp_path / "img").mkdir(); Image.new("RGB", (1200, 1600), (120, 100, 80)).save(tmp_path / "img" / "a.jpg")
    _wav(tmp_path / "voice" / "lines" / "00.wav", 3.0)
    _wav(tmp_path / "voice" / "lines" / "01.wav", 2.0)
    _wav(paroles.segment_path(tmp_path, PAROLE), 7.5, 110)
    return tmp_path


def test_la_vraie_voix_remplace_la_phrase_et_s_affiche(tmp_path):
    from auracontent.channels.frontieres.frames import Renderer
    ep = _episode(tmp_path)
    timing = voice.build(ep)                     # 2 phrases du narrateur (voice/lines) + l'extrait
    assert [ln.get("parole") for ln in timing["lines"]] == [None, "sel", None]
    p = timing["lines"][1]
    assert abs((p["t1"] - p["t0"]) - 7.5) < 0.05 and p["text"].startswith("Je suis venu")   # la traduction s'affiche
    with wave.open(str(ep / "voice" / "voice.wav")) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768
    assert np.sqrt(np.mean(x[int((p["t0"] + 1) * SR):int((p["t1"] - 1) * SR)] ** 2)) > 0.02   # on l'entend
    tl = timeline.load(ep)
    assert len(tl.paroles) == 1 and all("venu" not in w[2] for c in tl.chunks for w in c[2])   # pas sous-titrée deux fois
    r = Renderer(ep, tl)
    assert r.bands and r.paroles[0]["env"] is not None
    for t in (1.0, tl.paroles[0][0] + 2, tl.lines[2][0] + 0.5):
        fr = r.frame(int(t * 30))
        assert fr.shape == (1920, 1080, 3)
    gray = r.frame(int(1.0 * 30)).astype(int)
    assert np.abs(gray[200:900, :, 0] - gray[200:900, :, 2]).mean() < 3          # sombre : noir et blanc


def test_paroles_refusees(tmp_path):
    plan = {"lines": [dict(PAROLE), {"text": "Le narrateur reprend."}], "paroles": {"sel": {"file": "File:X.ogg"}}}
    errs, _ = lint.check(plan, [])
    assert any("1re phrase" in e for e in errs)                      # l'accroche est au narrateur
    assert any("« qui »" in e for e in errs)
    plan["lines"] = [{"text": "Le narrateur ouvre."}, dict(PAROLE, end=60)]
    plan["paroles"] = {"sel": {"fichier": "paroles/src/onu.wav", "qui": "Thomas Sankara", "titre": "Président"}}
    errs, _ = lint.check(plan, [])
    assert any("« licence »" in e for e in errs) and any("de 2 à 15 s" in e for e in errs)
    plan["paroles"] = {"sel": dict(ENTRY, ou="voix clonée par ElevenLabs")}
    plan["lines"][1] = dict(PAROLE)
    errs, _ = lint.check(plan, [])
    assert any("jamais de voix recréée" in e for e in errs)


def test_licence_commons_controlee():
    assert paroles.check_commons("File:A.ogg", {"mediatype": "AUDIO", "license": "Public domain", "text": ""}) == []
    assert paroles.check_commons("File:A.ogg", {"mediatype": "AUDIO", "license": "CC BY-NC-SA 4.0", "text": ""})
    assert paroles.check_commons("File:A.webm", {"mediatype": "VIDEO", "license": "CC0", "text": "AI voice cloning demo"})


def test_citation_courte_et_sourcee():
    long = " ".join(["mot"] * 50) + "."
    errs, _ = lint.check({"lines": [{"text": "Une phrase."}]},
                         [{"type": "citation", "text": long, "qui": "", "source": "", "image": "a", "t0": 0, "t1": 3}])
    assert any("50 mots" in e for e in errs) and any("« qui »" in e for e in errs)
    errs, _ = lint.check({"lines": [{"text": "Une phrase."}]},
                         [{"type": "citation", "text": "Courte et juste.", "qui": "Sankara", "source": "1984",
                           "image": "a", "t0": 0, "t1": 3}])
    assert not [e for e in errs if e.startswith("[citation]")]


def test_credits_dans_la_description():
    txt = paroles.credits_text({"parole:sel": {"title": "File:A.ogg", "license": "Public domain", "qui": "Haïlé Sélassié",
                                               "ou": "SDN", "quand": "1936"}, "a": {"license": "CC0"}})
    assert txt == "Paroles d'archives : Haïlé Sélassié, SDN, 1936 (Wikimedia Commons, Public domain)."


def test_look_sombre_pour_tous_les_shorts():
    plan = timeline.with_brand({"lines": [{"text": "Une phrase."}]})
    assert plan["grade"] == "sombre" and plan["sous_titres"] == "bandeaux"
    assert timeline.with_brand({"grade": "clair", "lines": []})["grade"] == "clair"        # anciens Shorts : inchangés
    assert "grade" not in timeline.with_brand({"format": "long", "lines": []})
    errs = lint.text_errors({"grade": "clair", "lines": [{"text": "Une phrase."}]}, None, "2026-12-23")
    assert any(e.startswith("[look]") for e in errs)
    assert not [e for e in lint.text_errors({"grade": "clair", "lines": [{"text": "Une phrase."}]}, None, "2026-12-20")
                if e.startswith("[look]")]


@pytest.fixture(autouse=True)
def _sans_modele(monkeypatch):
    """Pas de téléchargement du modèle de détourage pendant les tests : la miniature prend la scène."""
    monkeypatch.setenv("MINIATURE_SANS_IA", "1")


def test_miniature_sans_sous_titres(tmp_path):
    from PIL import Image
    from auracontent.channels.frontieres.frames import Renderer
    ep = _episode(tmp_path, hook=["IL MONTE", "À LA TRIBUNE"], hook_date="1936")
    voice.build(ep)
    r = Renderer(ep, timeline.load(ep))
    out = r.cover(ep / "out" / "cover.jpg")
    assert Image.open(out).size == (1080, 1920) and out.stat().st_size < 2_000_000
    assert r.bands and r.captions                       # remis en place après la miniature


def test_miniature_sur_une_autre_archive(tmp_path):
    from PIL import Image
    from auracontent.channels.frontieres.frames import Renderer
    ep = _episode(tmp_path, hook=["IL MONTE"], hook_date="1936", miniature_image="b", images={"b": "File:B.jpg"})
    Image.new("RGB", (1200, 1600), (250, 250, 250)).save(ep / "img" / "b.jpg")       # archive claire, l'ouverture est foncée
    voice.build(ep)
    r = Renderer(ep, timeline.load(ep))
    a = np.asarray(Image.open(r.cover(ep / "out" / "cover.jpg")).convert("L"), float)[450:900].mean()
    r.plan = dict(r.plan); r.plan.pop("miniature_image")
    b = np.asarray(Image.open(r.cover(ep / "out" / "cover2.jpg")).convert("L"), float)[450:900].mean()
    assert a > b + 40 and r.shots[0]["image"] == "a"            # fond = l'archive claire ; la vidéo garde son ouverture
    assert any(e.startswith("[miniature]") for e in lint.check({"lines": [{"text": "x"}], "miniature_image": "z"}, [])[0])


def test_carnet_grandit_seul(tmp_path):
    root = tmp_path / "frontieres"; root.mkdir()
    paroles.carnet_note("File:A.ogg", root, qui="Haïlé Sélassié", passages=[{"start": 1, "end": 5}], utilise_par=["ep1"])
    paroles.carnet_note("File:A.ogg", root, passages=[{"start": 1, "end": 5}], utilise_par=["ep2"])
    (e,) = paroles.carnet_load(root)
    assert e["qui"] == "Haïlé Sélassié" and e["passages"] == [{"start": 1, "end": 5}] and e["utilise_par"] == ["ep1", "ep2"]


def test_un_short_sur_deux_avec_une_voix(tmp_path):
    root = tmp_path / "frontieres"
    for name, lines in (("2026-12-20-a", [{"text": "x"}]), ("2026-12-21-b", [{"text": "x"}, dict(PAROLE)])):
        (root / name).mkdir(parents=True)
        (root / name / "plan.json").write_text(json.dumps({"lines": lines}))
    assert paroles.conseil(root) == "libre"                       # le dernier Short avait une vraie voix
    (root / "2026-12-22-c").mkdir(); (root / "2026-12-22-c" / "plan.json").write_text(json.dumps({"lines": [{"text": "x"}]}))
    assert paroles.conseil(root) == "voix"
    hist = [{"lines": [{"text": "Sans voix."}]}]
    plan = {"lines": [{"text": "Une phrase sans voix d'archive."}]}
    assert any(e.startswith("[voix]") for e in lint.text_errors(plan, hist, "2026-12-23"))
    plan["note_voix_archives"] = "Actualité Universal écoutée : seul le commentateur parle."
    assert not any(e.startswith("[voix]") for e in lint.text_errors(plan, hist, "2026-12-23"))
    plan = {"lines": [{"text": "Le narrateur ouvre."}, dict(PAROLE)], "paroles": {"sel": dict(ENTRY)}}
    assert not any(e.startswith("[voix]") for e in lint.text_errors(plan, hist, "2026-12-23"))


def test_library_of_congress_droits_controles(monkeypatch):
    class R:
        def __init__(self, d): self.d = d
        def raise_for_status(self): pass
        def json(self): return self.d
    free = {"item": {"title": "Address by Kwame Nkrumah", "rights_advisory": "No known restrictions on publication."},
            "resources": [{"files": [[{"mimetype": "audio/mpeg", "url": "https://tile.loc.gov/a.mp3", "size": 10}]]}]}
    monkeypatch.setattr(paroles.requests, "get", lambda *a, **k: R(free))
    m = paroles.loc_media("12345")
    assert m["url"].endswith("a.mp3") and m["mediatype"] == "AUDIO"
    closed = dict(free, item={"title": "x", "rights_advisory": "Rights status not evaluated."})
    monkeypatch.setattr(paroles.requests, "get", lambda *a, **k: R(closed))
    import pytest
    with pytest.raises(paroles.NotUsable):
        paroles.loc_media("12345")


def test_carnet_de_la_chaine_lisible():
    from config.settings import BASE_DIR
    entries = paroles.carnet_load(BASE_DIR / "episodes" / "frontieres")
    # « ecouter » note aussi un enregistrement seulement écouté : pas encore de "qui", mais sa transcription
    assert entries and all(e.get("source") and (e.get("qui") or e.get("ecoute")) for e in entries)


def test_ecoute_gemini_traduit_et_dit_qui_parle(tmp_path, monkeypatch):
    class R:
        status_code = 200
        def raise_for_status(self): pass
        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": json.dumps([
                {"debut": 7.9, "fin": 16.4, "texte": "ሕዝቦች ሁሉ", "traduction": "Tous les peuples", "langue": "amharique",
                 "qui": "Haïlé Sélassié"}, {"debut": "x"}])}]}}]}
    sent = {}
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(paroles.requests, "post", lambda url, **kw: sent.update(url=url, **kw) or R())
    _wav(tmp_path / "e.wav", 3.0)
    segs = paroles.gemini_listen(tmp_path / "e.wav", offset=460)
    assert segs == [{"t0": 467.9, "t1": 476.4, "texte": "ሕዝቦች ሁሉ", "traduction": "Tous les peuples", "langue": "amharique",
                     "qui": "Haïlé Sélassié", "par": paroles.LISTEN_MODELS[0]}]
    assert sent["json"]["contents"][0]["parts"][0]["inline_data"]["mime_type"] == "audio/ogg"


def test_rattrapage_des_miniatures(tmp_path, monkeypatch):
    """Épisode déposé sans miniature : seule l'image d'ouverture est retéléchargée, .jpg déposé une seule fois."""
    import auracontent.channels.frontieres.cli as cli
    from PIL import Image
    (tmp_path / "frontieres" / "2026-12-22-x").mkdir(parents=True)
    ep = _episode(tmp_path / "frontieres" / "2026-12-22-x", hook=["IL MONTE"], hook_date="1936",
                  images={"a": "File:A.jpg", "z": "File:Z.jpg"})
    voice.build(ep)
    hf = "frontieres-shorts/20261222_x.mp4"
    (ep / "publication.json").write_text(json.dumps({"hf": hf}))
    fetched, up = [], []
    def fake_fetch(tmp):
        p = json.loads((tmp / "plan.json").read_text()); fetched.append(sorted(p["images"]))
        (tmp / "img").mkdir(exist_ok=True)
        for k in p["images"]:
            Image.new("RGB", (800, 1000), (90, 90, 90)).save(tmp / "img" / f"{k}.jpg")
    have = {hf}
    class Api:
        def __init__(self, **k): pass
        def list_repo_files(self, **k): return set(have)
    import huggingface_hub, auracontent.services.publishing.hf_storage as hs
    monkeypatch.setattr(cli.commons, "fetch", fake_fetch)
    monkeypatch.setattr(huggingface_hub, "HfApi", Api)
    monkeypatch.setattr(hs, "_upload_with_retry", lambda api, c, p, r, m: (up.append(p), have.add(p)))
    assert cli.rattraper_miniatures(tmp_path / "frontieres") == 1
    assert up == ["frontieres-shorts/20261222_x.jpg", "frontieres-shorts/20261222_x.documentaire"] and fetched == [["a"]]
    assert cli.rattraper_miniatures(tmp_path / "frontieres") == 0                 # marqueurs : .jpg et .documentaire
    # miniature d'avant la charte (déjà posée sur YouTube) : refaite une fois, et son .miniature retiré
    have.discard("frontieres-shorts/20261222_x.documentaire"); have.add("frontieres-shorts/20261222_x.miniature")
    deleted = []
    Api.delete_file = lambda self, path, **k: (deleted.append(path), have.discard(path))
    assert cli.rattraper_miniatures(tmp_path / "frontieres") == 1
    assert deleted == ["frontieres-shorts/20261222_x.miniature"]
    assert cli.rattraper_miniatures(tmp_path / "frontieres") == 0


def test_interprete_par_dessus_la_vraie_voix():
    orig = np.full(int(4 * SR), 0.3, np.float32)
    fr = np.full(int(3.5 * SR), 0.2, np.float32)
    out = paroles.mix_dub(orig, fr)
    assert len(out) >= int((paroles.DUB_LEAD + 3.5 + 0.3) * SR)          # l'interprète finit sa phrase
    lead = out[: int(0.5 * SR)].mean(); under = out[int(2 * SR): int(3 * SR)].mean()
    assert lead > 0.25 and abs(under - (0.3 * paroles.DUB_UNDER + 0.2)) < 0.02   # vraie voix seule, puis baissée
    assert paroles.wants_dub({"traduction": "x"}) and not paroles.wants_dub({"traduction": "x", "doublage": False})
    assert not paroles.wants_dub({"text": "déjà en français"})


def test_interprete_lu_une_fois(tmp_path, monkeypatch):
    import auracontent.services.audios.audio as audio
    (tmp_path / "plan.json").write_text(json.dumps({"paroles": {"sel": {"interprete": "Kore"}}}))
    calls = []
    class Eng:
        engines = {"gemini": 1}
        def __init__(self, cfg, output_dir): self.cfg = cfg
        def _gemini(self, text, role, path):
            calls.append((self.cfg["gemini"][role]["voice"], text)); _wav(path, 2.0)
    monkeypatch.setattr(audio, "AudioEngine", Eng)
    ln = dict(PAROLE, doublage=True)
    read = lambda p: np.zeros(10, np.float32)
    paroles.interpret(tmp_path, ln, read); paroles.interpret(tmp_path, ln, read)
    assert calls == [("Kore", PAROLE["traduction"])]                       # gardé : pas relu
    assert paroles.credits_text({"parole:sel": {"qui": "X", "license": "CC0", "doublage": True}}).endswith(
        "Traduction dite par une voix de synthèse.")


def test_interprete_ne_lit_pas_sa_consigne(tmp_path, monkeypatch):
    """Mandela, 24/12/2026 : Gemini 3.8 disait la consigne avant la traduction (20,4 s pour 16 mots)."""
    import base64
    import auracontent.services.audios.audio as audio
    eng = audio.AudioEngine.__new__(audio.AudioEngine)
    eng.cfg = {"gemini": {"interprete": {"voice": "Charon", "style": "CONSIGNE"}}}
    eng.gemini_models, eng.gemini_key, eng._last_gemini_call = ["gemini-3.8-flash-tts"], "x", 0.0
    eng.GEMINI_MIN_INTERVAL = 0
    monkeypatch.setattr(eng, "_directions", lambda scene: [], raising=False)
    sent = []
    class R:
        status_code = 200
        def json(self): return {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(b"\0\0" * 24000).decode()}}]}}]}
    monkeypatch.setattr(audio.requests, "post", lambda url, json, **k: (sent.append(json), R())[1])
    eng._gemini("Bonjour.", "interprete", tmp_path / "a.wav")
    part = sent[0]["contents"][0]["parts"][0]
    assert part["text"] == "Bonjour." and part["speechMetadata"]["style"] == "CONSIGNE"

    (tmp_path / "plan.json").write_text(json.dumps({"paroles": {"sel": {}}}))
    calls = []
    class Long:
        engines = {"gemini": 1}
        def __init__(self, cfg, output_dir): pass
        def _gemini(self, text, role, path): calls.append(text); _wav(path, 30.0)
    monkeypatch.setattr(audio, "AudioEngine", Long)
    ln = dict(PAROLE, doublage=True)
    with pytest.raises(RuntimeError, match="trop long"):
        paroles.interpret(tmp_path, ln, voice._read)
    assert len(calls) == 2 and not paroles.dub_path(tmp_path, ln).exists()       # deux essais, rien de gardé


def test_tete_trouvee_dans_la_silhouette():
    """Miniature « affiche » : la tête du portrait détouré, pour ne jamais poser le texte dessus."""
    from PIL import Image, ImageDraw
    from auracontent.channels.frontieres import affiche
    a = Image.new("L", (1000, 1400)); d = ImageDraw.Draw(a)
    d.ellipse((380, 200, 620, 540), fill=255); d.rectangle((440, 480, 560, 640), fill=255); d.ellipse((150, 600, 850, 1800), fill=255)
    im = Image.new("RGBA", a.size); im.putalpha(a)
    cx, cy, h = affiche.tete(im)
    assert abs(cx - 500) < 25 and abs(cy - 380) < 60 and 300 < h < 430
    assert affiche._maj("xiiie siècle • Sosso") == "XIIIe SIÈCLE • SOSSO"
    assert affiche._coupe("ÉLU DEPUIS SA CELLULE") == ["ÉLU DEPUIS", "SA CELLULE"]
    vide = Image.new("RGBA", a.size, (0, 0, 0, 255))
    assert affiche.tete(vide) is None                                             # pas un portrait : la scène


def test_charte_miniature_longue_et_filigrane(tmp_path, monkeypatch):
    """Miniatures « documentaire » (bandeau, filet, aucun logo) ; le nom de la chaîne en filigrane, Shorts et long."""
    monkeypatch.setenv("MINIATURE_SANS_IA", "1")
    from PIL import Image
    from auracontent.channels.frontieres import affiche
    from auracontent.channels.frontieres.frames import Renderer
    (tmp_path / "s").mkdir(); (tmp_path / "l").mkdir()
    ep = _episode(tmp_path / "s", hook=["IL MONTE", "À LA TRIBUNE"], hook_date="1936")
    voice.build(ep)
    wm = Renderer(ep, timeline.load(ep)).wm
    assert wm is not None and wm[0].shape[1] == 230 and wm[0].shape[0] < 100      # Short : le nom, pas le disque AF (carré)
    r = Renderer(ep, timeline.load(ep)); hook = r.hook
    c = np.asarray(Image.open(r.cover(ep / "out" / "cover.jpg")).convert("RGB")).astype(int)
    assert r.wm is not None and r.hook is hook                                    # la vidéo garde son habillage
    assert (np.abs(c[275:380] - np.array(affiche.BRIQUE)).sum(-1) < 40).mean() > 0.7    # bandeau visible dans la zone 3:4
    creme = np.abs(c - np.array(affiche.CREME)).sum(-1) < 60
    assert creme[1000:1650].mean() > 0.03 and creme[1690:].mean() < 0.001        # ligne choc en bas, dans la zone 3:4
    ep = _episode(tmp_path / "l", format="long", miniature=["GENÈVE 1936", "SIFFLÉ DEVANT LE MONDE"])
    voice.build(ep)
    r = Renderer(ep, timeline.load(ep))
    assert r.wm is not None and r.wm[0].shape[1] == 250          # long : le nom de la chaîne, 250 px
    a = np.asarray(Image.open(r.cover(ep / "out" / "cover.jpg")).convert("RGB")).astype(int)
    assert a.shape == (720, 1280, 3)
    near = lambda c: (np.abs(a - np.array(c)).sum(-1) < 60).mean()     # noqa: E731
    assert near(affiche.CREME) > 0.01 and 0.0005 < near(affiche.BRIQUE) < 0.03     # un filet rouge, pas un bloc
