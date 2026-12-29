"""1er commentaire YouTube propre à chaque vidéo : le plan d'abord, sinon la question de la légende."""
from auracontent.channels.config import load_channel_config
from auracontent.cli import publish
from auracontent.services.publishing import hf_storage
from auracontent.services.publishing.caption import build_first_comment, closing_question

CETSHWAYO = ("Août 1882 : le roi zoulou est reçu par la reine Victoria. Londres devait-il rendre son trône à celui qui avait "
             "anéanti ses soldats ? #histoire #zoulou #avantlesfrontieres")
QUESTION = "Londres devait-il rendre son trône à celui qui avait anéanti ses soldats ?"


def test_question_de_la_legende():
    assert closing_question(CETSHWAYO) == QUESTION
    assert closing_question("Accroche. Qui a gagné ? #histoire\n\n0:00 Début\nSources : x ?") == "Qui a gagné ?"
    assert closing_question("Une phrase. #histoire") == "" == closing_question("")


def test_question_vague_ignoree():
    assert closing_question("Noël 1914. Tu connaissais cette histoire ? #histoire") == ""


def test_le_plan_passe_avant():
    assert build_first_comment(" Mort naturelle ou poison ? ", CETSHWAYO, ["A"], "T") == "Mort naturelle ou poison ?"
    assert build_first_comment("Pour ou contre ?", CETSHWAYO, None) == "Pour ou contre ?"


def test_relance_choisie_par_le_titre():
    relances = ["A", "B", "C", "D"]
    choix = {build_first_comment("", CETSHWAYO, relances, f"Titre {i}") for i in range(30)}
    assert len(choix) == 4 and all(c.startswith(QUESTION + "\n\n") for c in choix)
    assert build_first_comment("", CETSHWAYO, relances, "T") == build_first_comment("", CETSHWAYO, relances, "T")


def test_ancien_format_et_chaine_sans_commentaire():
    assert build_first_comment("", "Sans question.", "Phrase unique") == "Phrase unique"
    assert build_first_comment("", CETSHWAYO, None) is None


def test_config_des_chaines():
    for chaine in ("mystery", "frontieres", "frontieres_shorts"):
        relances = load_channel_config(chaine)["publish"]["first_comment"]
        assert len(relances) >= 3 and all(isinstance(r, str) and r.strip() for r in relances)


def test_depot_a_cote_de_la_video(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    monkeypatch.setenv("HF_TOKEN", "x")
    monkeypatch.setattr(hf_storage, "HfApi", lambda token=None: None)
    envois = {}
    monkeypatch.setattr(hf_storage, "_upload_with_retry", lambda api, contenu, chemin, *a, **k: envois.update({chemin: contenu}))
    chemin = hf_storage.upload_video(str(video), "Sujet", "r", "d", "légende", comment="Pour ou contre ?")
    assert envois[chemin.removesuffix(".mp4") + ".comment"] == "Pour ou contre ?".encode()


def test_lecture_absente(monkeypatch):
    monkeypatch.setattr(publish.requests, "get", lambda url, timeout: type("R", (), {"status_code": 404, "content": b"Not found"})())
    assert publish._fetch_comment("https://x/v.comment") == ""
