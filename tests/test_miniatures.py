"""Miniatures personnalisées des Shorts (youtube_thumbs.py) : jamais bloquantes, posées une fois la vidéo traitée."""
from auracontent.services.publishing import youtube_thumbs as yt


def test_meme_video_malgre_le_titre_coupe():
    assert yt.same_video("Le maréchal Ney a été fusillé et il serait mort e",
                         "Le maréchal Ney a été fusillé… et il serait mort en Amérique ?")
    assert yt.same_video("La gare d'Orsay", "La gare d’Orsay !")
    assert not yt.same_video("Napoléon à Fontainebleau", "Richelieu et La Rochelle")
    assert not yt.same_video("", "Quelque chose")


def test_chaine_sans_acces_ignoree(monkeypatch, capsys):
    monkeypatch.setattr(yt, "load_channel_config", lambda c: {"publish": {"hf_repo": "r", "miniatures": {
        "client_id_env": "X_ID", "client_secret_env": "X_S", "refresh_token_env": "X_T"}}})
    for k in ("X_ID", "X_S", "X_T"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(yt, "recent_covers", lambda *a: (_ for _ in ()).throw(AssertionError("pas d'appel HF")))
    yt.run_channel("mystery")
    assert "accès YouTube absent" in capsys.readouterr().out
    monkeypatch.setattr(yt, "load_channel_config", lambda c: {"publish": {}})
    yt.run_channel("finance")   # pas de section miniatures : rien


def test_pose_quand_traitee_et_marque(monkeypatch):
    monkeypatch.setattr(yt, "load_channel_config", lambda c: {"publish": {"hf_repo": "r", "hf_folder": "videos",
                                                                        "miniatures": {"attente_min": 0}}})
    monkeypatch.setattr(yt, "access_token", lambda cfg: "tok")
    monkeypatch.setattr(yt, "recent_covers", lambda *a: [
        {"path": "videos/a.mp4", "title_url": "", "cover_url": "u1", "fallback_title": "Ney fusillé et vivant", "has_title": False},
        {"path": "videos/b.mp4", "title_url": "", "cover_url": "u2", "fallback_title": "Orsay la gare devenue musée", "has_title": False}])
    monkeypatch.setattr(yt, "channel_videos", lambda tok: [
        {"id": "A", "title": "Ney fusillé… et vivant ?", "status": "succeeded"},
        {"id": "B", "title": "Orsay, la gare devenue musée", "status": "processing"}])

    class R:
        content = b"jpg"
    monkeypatch.setattr(yt.requests, "get", lambda *a, **k: R())
    posed, marked = [], []
    monkeypatch.setattr(yt, "set_thumbnail", lambda tok, vid, img: posed.append(vid))
    monkeypatch.setattr(yt, "mark_cover_done", lambda repo, path, vid: marked.append((path, vid)))
    yt.run_channel("mystery")
    assert posed == ["A"] and marked == [("videos/a.mp4", "A")]   # B encore en traitement : reprise plus tard


def test_erreur_jamais_bloquante(monkeypatch):
    monkeypatch.setattr(yt, "run_channel", lambda c: (_ for _ in ()).throw(RuntimeError("boom")))
    assert yt.main(["mystery"]) == 0
