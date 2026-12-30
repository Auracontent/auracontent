"""Miniatures « une idée », ouverture et fin nettes des Shorts, pont vers les longs (30/12/2026, demandes du créateur)."""
import json

import numpy as np
import pytest
from PIL import Image, ImageDraw

from auracontent.channels.frontieres import affiche, description, lint, miniatures, stats, timeline

J = "2026-12-31"
BON = {"miniature": ["CE ROI A BRÛLÉ", "SON PROPRE PALAIS"], "miniature_style": "visage", "miniature_idee": "Un roi africain a brûlé son palais"}


def _errs(regle, plan, date=J, history=()):
    return [e for e in lint.text_errors(plan, list(history), date) if e.startswith(f"[{regle}]")]


def _lignes(*fin):
    return [{"text": t} for t in ("Un président perd l'élection et s'en va.", "Lusaka, 1991.", "Il obtient 24 % des voix.", *fin)]


@pytest.mark.parametrize("change", [
    {"miniature": ["CENDRE"]}, {"miniature": ["un deux trois quatre cinq six sept huit neuf"]}, {"miniature": ["a b", "c", "d", "e"]},
    {"miniature_idee": ""}, {"miniature_couleurs": ["or"]}, {"miniature_couleurs": ["or", "vert"]}, {"miniature_date": "le 26 février 1885"},
    {"miniature_style": "recit", "miniature_images": ["@carte"]},
    {"miniature_style": "droite"}, {"miniature_lueur": "bleue"}, {"miniature_accent": "FEU"},
    {"miniature_decor": {"prompt": "a king on his throne, portrait"}}, {"miniature_decor": {"prompt": "soldiers at night"}}, {"miniature_decor": {}}])
def test_miniature_refusee(change):
    assert not miniatures.problemes(BON) and miniatures.problemes({**BON, **change})
    assert _errs("miniature", {"lines": _lignes(), **BON, **change}) and not _errs("miniature", {"lines": _lignes(), **BON, **change}, "2026-12-30")


def test_composition_differente_du_long_precedent():
    p = {"format": "long", "miniature": ["QUI CROIRE ?"], "miniature_style": "droite", "miniature_photos": ["b"], "images": {"b": 1}}
    assert miniatures.problemes(p, [p]) and not miniatures.problemes(p, [p, {**p, "miniature_style": "affiche"}])
    assert _errs("miniature", {**p, "lines": _lignes()}, history=[p, {"format": "short"}])


def test_visage_de_l_archive_et_zones_libres(monkeypatch):
    a = Image.new("L", (1000, 1400)); d = ImageDraw.Draw(a); d.ellipse((380, 200, 620, 540), fill=255); d.rectangle((300, 520, 700, 1400), fill=255)
    im = Image.new("RGB", a.size, (128, 110, 90)); rgba = im.convert("RGBA"); rgba.putalpha(a)
    monkeypatch.setattr(affiche, "detoure", lambda _: rgba)
    for st in miniatures.STYLES["long"][:3]:
        o = miniatures.compose("long", im, "QUI CROIRE ?", st, visage=[.5, .26, .24])
        creme = np.abs(o.astype(int) - np.array(affiche.CREME)).sum(-1) < 60
        assert o.shape == (720, 1280, 3) and creme.mean() > 0.01
        cx = {"affiche": .5, "droite": .735, "gauche": .265}[st]; cy = .648 if st == "affiche" else .444
        assert not creme[int(720 * cy) - 90:int(720 * cy) + 90, int(1280 * cx) - 60:int(1280 * cx) + 60].any()     # rien sur le visage
    o = miniatures.compose("short", im, "VICTOIRE SANS LENDEMAIN", "visage", visage=[.5, .26, .24])
    creme = np.abs(o.astype(int) - np.array(affiche.CREME)).sum(-1) < 60
    assert o.shape == (1920, 1080, 3) and creme[1100:1560].mean() > 0.02 and not creme[1600:].any()


def test_six_formats_de_short_sans_repetition(monkeypatch):
    monkeypatch.setenv("MINIATURE_SANS_IA", "1")
    st = miniatures.STYLES["short"]; h = [{"miniature_style": s} for s in st]
    assert len(st) == 8 and not miniatures.problemes({**BON, "miniature_style": st[0]}, h)
    h = h[:6]; st = st[:6]
    for s in st[-3:]:
        assert any("déjà prise" in e for e in miniatures.problemes({**BON, "miniature_style": s, "miniature_images": ["a", "b"], "images": {"a": 1, "b": 2}}, h))
    assert not miniatures.problemes({**BON, "miniature_style": "trio", "miniature_images": ["a", "b"], "images": {"a": 1, "b": 2}})
    assert miniatures.problemes({**BON, "miniature_style": "trio"}) and miniatures.problemes({**BON, "miniature_style": "trio", "miniature_images": ["a", "z"], "images": {"a": 1}})
    im = Image.new("RGB", (900, 1200), (120, 100, 80))
    for s in st:                                                            # sans modèle de détourage aussi, le quart bas reste vide
        o = miniatures.compose("short", im, "ILS ONT DIT NON", s, accent="NON", autres=[im, im, im])
        creme = np.abs(o.astype(int) - np.array(affiche.CREME)).sum(-1) < 60
        assert o.shape == (1920, 1080, 3) and creme.mean() > 0.005 and not creme[1650:].any()


def test_long_montre_plusieurs_photos():
    p = {"format": "long", "miniature": ["QUI CROIRE ?"], "miniature_style": "affiche", "miniature_image": "a", "images": dict.fromkeys("abcde", 1)}
    assert miniatures.problemes(p) and miniatures.problemes({**p, "miniature_photos": ["a"]}) and miniatures.problemes({**p, "miniature_photos": ["z"]})
    assert not miniatures.problemes({**p, "miniature_photos": ["b", "c"]})
    un = {"image": "a", "plein": True}; deux = {"image": "b", "x": .7, "y": .4, "taille": .5}
    q = {**p, "miniature_style": "libre"}
    assert miniatures.problemes({**q, "miniature_calques": [un]}) and not miniatures.problemes({**q, "miniature_calques": [un, deux]})
    assert not miniatures.problemes({**q, "miniature_calques": [un, deux]}, [{"miniature_style": "libre"}])       # libre : jamais « déjà pris »
    assert miniatures.problemes({**q, "miniature_calques": [un, {**deux, "x": 40}]}) and miniatures.problemes(q)


def test_composition_libre_garde_l_identite_et_alerte(monkeypatch):
    a = Image.new("L", (1000, 1400)); d = ImageDraw.Draw(a); d.ellipse((380, 200, 620, 540), fill=255); d.rectangle((300, 520, 700, 1400), fill=255)
    im = Image.new("RGB", a.size, (30, 160, 220)); rgba = im.convert("RGBA"); rgba.putalpha(a)
    monkeypatch.setattr(affiche, "detoure", lambda _: rgba)
    cal = [({"image": "f", "plein": True}, im), ({"image": "roi", "x": .5, "y": .35, "taille": .4, "visage": [.5, .26, .24]}, im)]
    for fmt, taille in (("short", (1920, 1080, 3)), ("long", (720, 1280, 3))):
        al = []; o = miniatures.libre(fmt, cal, "QUI CROIRE ?", {"y": .68, "taille": .08}, alertes=al)
        assert o.shape == taille and not al
        assert o[..., 2].mean() < o[..., 0].mean() + 3                     # l'archive bleue passe au noir et blanc chaud de la chaîne
        al = []; miniatures.libre(fmt, cal, "QUI CROIRE ?", {"y": .38}, alertes=al); assert any("visage" in m for m in al)
    al = []; miniatures.libre("short", cal, "QUI CROIRE ?", {"y": .9}, alertes=al); assert any("YouTube" in m for m in al)


def test_recit_deux_images_date_et_bande():
    p = {**BON, "miniature_style": "recit", "miniature_images": ["a", "@carte"], "images": {"a": 1}, "miniature_couleurs": ["blanc", "bande"], "miniature_date": "1884"}
    assert not miniatures.problemes(p)
    carte = miniatures.dessin("@carte", 540, 500); sans = miniatures.dessin("@afrique", 540, 500)
    assert np.abs(np.asarray(carte).astype(int) - np.asarray(sans)).mean() > 3                      # la règle
    al = []; o = miniatures.recit(Image.new("RGB", (900, 700), (120, 120, 120)), carte, "QUI A TRACÉ\nLES FRONTIÈRES\nDE L'AFRIQUE ?", ("a", "@carte"),
                                  couleurs=["blanc", "bande", "or"], date="1884", alertes=al).astype(int)
    rouge = (o[..., 0] > 135) & (o[..., 1] < 55) & (o[..., 2] < 60)
    assert o.shape == (1920, 1080, 3) and not al and rouge[640:820, :300].mean() > 0.3 and not rouge[:miniatures.HAUT].any() and rouge[950:1100].mean() > 0.2
    bas = o[1400:1700, 350:700]; assert (bas[..., 0] - bas[..., 2]).mean() > 25                       # le papier garde sa couleur


def test_image_ia_pour_la_miniature(tmp_path, monkeypatch):
    import io
    from auracontent.channels.frontieres import reconstitutions as R
    p = {**BON, "header": "BÉHANZIN · 1892", "images": {"a": 1}, "miniature_style": "recit", "miniature_images": ["salle", "a"],
         "miniature_ia": {"salle": {"prompt": "Diplomats around a long table, 1880s", "seed": 3, "format": "carre"}}}
    assert not miniatures.problemes(p)
    for m in ("king Behanzin on his throne", "portrait of an african king", "vintage newsreel of a harbour", "a massacre in a village square", "table"):
        assert miniatures.problemes({**p, "miniature_ia": {"salle": {"prompt": m}}}), m
    assert miniatures.problemes({**p, "miniature_ia": {}})                                  # clé inconnue
    vus = []

    def faux(prompt, seed, **k):
        vus.append((prompt, seed, k["model"]))
        if k["model"] == R.MODEL_REALISTE:
            raise R.Indisponible("quota")                                                  # le second modèle prend le relais
        b = io.BytesIO(); Image.new("RGB", k["taille"], (40, 90, 160)).save(b, "JPEG"); return b.getvalue()
    monkeypatch.setattr(R, "generate_one", faux)
    im = miniatures.image_ia(tmp_path, p, "salle"); miniatures.image_ia(tmp_path, p, "salle")
    assert im.size == (1088, 1088) and len(vus) == 2 and "no recognizable face" in vus[0][0] and vus[0][1] == 3        # gardée ensuite
    o = miniatures.recit(im, im, "UN ROI DIT NON", ("salle", "a"), ia=p["miniature_ia"]).astype(int)
    assert o[400:700, :, 2].mean() > o[400:700, :, 0].mean() + 20 and abs(o[1500:1800, :, 2].mean() - o[1500:1800, :, 0].mean()) < 25
    monkeypatch.setattr(R, "generate_one", lambda *a, **k: (_ for _ in ()).throw(R.Indisponible("quota")))
    assert miniatures.image_ia(tmp_path / "x", p, "salle") is None
    assert "IA" in description.miniature_line(p)


def test_decor_ia_facultatif(tmp_path, monkeypatch):
    from auracontent.channels.frontieres import reconstitutions as R
    p = {"miniature_decor": {"prompt": "earthen palace walls at night"}}
    monkeypatch.setattr(R, "generate_one", lambda *a, **k: (_ for _ in ()).throw(R.Indisponible("quota")))
    assert miniatures.decor(tmp_path, p) is None and miniatures.decor(tmp_path, {}) is None       # le moteur peint le fond
    assert "IA" in description.miniature_line(p) and not description.miniature_line({})


def test_fin_du_short():
    q = {"question_ecran": "Ce président avait-il le choix ?"}
    assert not _errs("chute", {"lines": _lignes("La Zambie change alors de drapeau politique."), **q})
    assert _errs("chute", {"lines": _lignes("Le président perd l'élection de 1991 et s'en va."), **q})
    assert _errs("chute", {"lines": _lignes("Qui l'a remplacé ?"), **q})
    assert not _errs("chute", {"lines": _lignes("Le président perd l'élection de 1991 et s'en va."), **q}, "2026-12-30")
    assert not _errs("ecran", {"lines": _lignes(), **q})
    for m in ("", "Quel autre roi voulez-vous voir ?", "Tu connaissais ce président ?", "Ce président devait-il vraiment quitter le pouvoir après cette élection perdue ?"):
        assert _errs("ecran", {"lines": _lignes(), "question_ecran": m})


def test_short_net_seulement_les_nouveaux_shorts():
    p = {"hook": ["A"], "end_title": "X"}
    n = timeline.short_net(p, J)
    assert n["net"] and n["end_title"] == "" and n["end_card_seconds"] == timeline.QUEUE_NETTE and n["hook"] == ["A"]
    assert timeline.short_net(p, "2026-12-30") is p and timeline.short_net(p, None) is p
    assert timeline.short_net({"format": "long"}, J) == {"format": "long"}


def test_paroles_des_la_premiere_image(tmp_path):
    from auracontent.channels.frontieres.frames import Renderer
    ep = tmp_path / f"{J}-essai"; (ep / "img").mkdir(parents=True); (ep / "voice").mkdir()
    Image.new("RGB", (1200, 1600), (20, 20, 20)).save(ep / "img" / "a.jpg")
    t = ["Un président perd l'élection.", "Il s'en va."]
    (ep / "voice" / "timing.json").write_text(json.dumps({"duration": 9.0, "lines": [
        {"t0": 4.0 * i, "t1": 4.0 * i + 3, "text": x} for i, x in enumerate(t)]}))
    (ep / "plan.json").write_text(json.dumps({"lines": [{"text": x} for x in t], "hook": ["IL PERD"], "hook_date": "1991", "end_title": "FIN",
        "question_ecran": "Avait-il le choix ?", "shots": [{"from": 0, "to": "fin", "image": "a", "keys": [[0, .5, .5, .6]]}]}))
    tl = timeline.load(ep); r = Renderer(ep, tl)
    assert r.hook is None and abs(tl.dur - (timeline.LEAD_IN + 7.0 + timeline.QUEUE_NETTE)) < 0.01       # le silence de fin est coupé
    assert (r.frame(0)[1150:1450, 70:700] > 235).all(-1).mean() > 0.1                                   # la phrase, dès l'image 0
    rouge = lambda f: ((f[190:450, :, 0] > 170) & (f[190:450, :, 1] < 70)).mean()     # noqa: E731
    assert rouge(r.frame(0)) < 0.01 < 0.08 < rouge(r.frame(tl.nframes - 1))


def test_description_et_pont():
    assert "• Suez\nhttps://" in description.videos_liees({"videos_liees": [{"titre": "Suez", "url": "https://youtu.be/x"}]})
    assert _errs("videos_liees", {"lines": _lignes(), "videos_liees": [{"titre": "x", "url": "http://ailleurs.fr"}]})
    v = lambda i, t, n, f: {"id": i, "title": t, "views": n, "fmt": f}     # noqa: E731
    txt = "\n".join(stats.ponts([v("a", "Nkrumah libère le Ghana", 100, "short"), v("b", "Kaunda perd l'élection", 900, "short"),
                                 v("c", "Un roi", 90, "short"), v("d", "Nkrumah : sa statue a été décapitée", 50, "long")]))
    assert "**Relier** « Nkrumah" in txt and "watch?v=d" in txt and "**Prolonger** « Kaunda" in txt and "Un roi" not in txt


def test_la_miniature_regardee_est_celle_deposee(tmp_path, monkeypatch):
    from auracontent.channels.frontieres import cli
    from auracontent.services.publishing import hf_storage
    (tmp_path / "out").mkdir(); (tmp_path / "out" / "x.mp4").write_bytes(b"0"); (tmp_path / "miniature.jpg").write_bytes(b"1")
    (tmp_path / "plan.json").write_text(json.dumps({"title": "t", "miniature_style": "libre", "lines": []}))
    recu = {}
    monkeypatch.setattr(hf_storage, "upload_video", lambda *a, **k: recu.update(k) or "x")
    cli.upload(tmp_path, "frontieres_shorts")
    assert recu["cover"].endswith("miniature.jpg")


def test_description_les_credits_a_la_fin(tmp_path):
    (tmp_path / "out").mkdir(); (tmp_path / "out" / "chapitres.txt").write_text("0:00 L'enfant qui rampe\n0:44 Le Manden\n")
    (tmp_path / "plan.json").write_text(json.dumps({"caption": "Un enfant qui rampe. Quelle version crois-tu ? #histoire #mali", "lines": [],
        "sources": ["https://ich.unesco.org/x"], "videos_liees": [{"titre": "Suez", "url": "https://youtu.be/x"}]}))
    t = description.build(tmp_path, "#afrique")
    ordre = [t.index(m) for m in ("Un enfant", "Abonne-toi", "0:00", "À découvrir", "Sources :", "#histoire #mali #afrique", "---", "Images :")]
    assert ordre == sorted(ordre)


def test_enjeu_des_longs_en_30_secondes():
    ls = [{"text": "mot " * 70}, {"text": "Qui a gagné ?"}]; p = {"format": "long", "lines": ls}
    assert _errs("question", p) and not _errs("question", p, "2026-12-30")


def test_themes_qui_portent():
    r = lambda n, s: {"fmt": "short", "views": n, "serie": s, "collection": None, "subscribersGained": 3}     # noqa: E731
    t = "\n".join(stats.themes([r(100, "Mali"), r(300, "Mali"), r(900, "Zoulou")]))
    assert "| Mali | short | 2 | 200 | 6 |" in t and "Zoulou" not in t


def test_short_cite_ses_sources_et_ses_auteurs(tmp_path):
    (tmp_path / "img").mkdir()
    (tmp_path / "plan.json").write_text(json.dumps({"sources": ["https://fr.wikipedia.org/wiki/Kaunda (né en 1924)", "https://www.cambridge.org/x"]}))
    (tmp_path / "img" / "credits.json").write_text(json.dumps({"a": {"author": "Icem4k", "license": "CC BY-SA 4.0"}, "b": {"author": "x", "license": "Public domain"}}))
    leg = "Kaunda perd l'élection. Avait-il le choix ? #histoire #zambie"
    t = description.build_short(tmp_path, leg)
    assert t.startswith(leg + "\n\nSources : Wikipédia, cambridge.org.\n") and "Icem4k (CC BY-SA 4.0), 1 archive du domaine public" in t
    long = description.build_short(tmp_path, "x" * 1940)
    assert "Sources" not in long and "Icem4k" in long                                       # les crédits restent toujours


def test_essai_sans_voix_ni_publication(tmp_path, monkeypatch):
    from auracontent.channels.frontieres import cli, commons
    monkeypatch.setenv("MINIATURE_SANS_IA", "1")
    ep = tmp_path / "2027-01-05-x"; ep.mkdir()
    (ep / "plan.json").write_text(json.dumps({"lines": [{"text": "Une phrase."}], "images": {"a": "File:A.jpg", "b": "File:B.jpg"}, **BON,
                                              "shots": [{"from": 0, "to": "fin", "image": "a"}]}))

    def fetch(t):
        assert list(json.loads((t / "plan.json").read_text())["images"]) == ["a"]            # seulement ce que la miniature montre
        (t / "img").mkdir(); Image.new("RGB", (900, 1200), (120, 100, 80)).save(t / "img" / "a.jpg")
    monkeypatch.setattr(commons, "fetch", fetch)
    assert cli.main([str(ep), "miniature", "--texte", "UN ROI / DIT NON"]) == 0
    assert Image.open(ep / "build" / "essai-miniature.jpg").size == (1080, 1920)
