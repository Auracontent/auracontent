"""Publication directe sur la page Facebook (Reels) : jamais bloquante, vidéo de page au-delà de 90 s."""
from auracontent.services.publishing import facebook as fb


class R:
    def __init__(self, d, code=200): self.d, self.status_code, self.text = d, code, str(d)
    def json(self): return self.d


def _cfg(monkeypatch):
    monkeypatch.setenv("FB_ID", "123"); monkeypatch.setenv("FB_TOK", "tok")
    return {"page_id_env": "FB_ID", "token_env": "FB_TOK", "format": "reel", "lien": "🎬 YouTube : https://y"}


def test_reel_en_trois_temps(monkeypatch):
    calls = []
    def post(url, params=None, data=None, headers=None, timeout=None):
        calls.append((url, (params or {}).get("upload_phase"), headers, params or data))
        if (params or {}).get("upload_phase") == "start":
            return R({"video_id": "V1", "upload_url": "https://rupload/V1"})
        return R({"success": True})
    monkeypatch.setattr(fb.requests, "post", post)
    monkeypatch.setattr(fb.requests, "get", lambda *a, **k: R({"status": {"video_status": "ready"}}))
    assert fb.publish(_cfg(monkeypatch), "https://hf/v.mp4", "Titre", "Légende #afrique", 60.0)
    assert [c[1] for c in calls] == ["start", None, "finish"]
    assert calls[1][2]["file_url"] == "https://hf/v.mp4" and calls[1][2]["Authorization"] == "OAuth tok"
    assert calls[2][3]["description"].endswith("🎬 YouTube : https://y")


def test_trop_long_pour_un_reel(monkeypatch):
    sent = []
    monkeypatch.setattr(fb.requests, "post", lambda url, **k: sent.append(url) or R({"id": "P1"}))
    assert fb.publish(_cfg(monkeypatch), "https://hf/v.mp4", "Titre", "Légende", 140.0)
    assert sent == [f"{fb.GRAPH}/{fb.GRAPH_VERSION}/123/videos"]


def test_jamais_bloquant(monkeypatch, capsys):
    monkeypatch.setattr(fb.requests, "post", lambda *a, **k: R({"error": {"message": "jeton expiré", "code": 190}}, 400))
    assert fb.publish(_cfg(monkeypatch), "u", "t", "c", 30.0) is False
    assert "jeton expiré" in capsys.readouterr().out
    monkeypatch.delenv("FB_TOK")
    assert fb.publish(_cfg(monkeypatch) | {"token_env": "ABSENT"}, "u", "t", "c") is False
    assert fb.publish({}, "u", "t", "c") is True


def test_un_episode_au_choix_facebook_seulement(monkeypatch):
    sent, marks = {}, []
    monkeypatch.setattr(fb, "_find_episode", lambda name: "frontieres-shorts/20261222_235900_Sifflé_à_Genève.mp4")
    monkeypatch.setattr(fb, "duration_of", lambda url: 75.0)
    monkeypatch.setattr(fb.requests, "get", lambda url, **k: R({}, 200) if False else type("T", (), {
        "status_code": 200, "text": "Sifflé à Genève, l'empereur parle encore" if url.endswith(".title") else "Légende #afrique"})())
    monkeypatch.setattr(fb, "publish", lambda cfg, url, title, caption, d: sent.update(cfg=cfg, url=url, title=title,
                                                                                         caption=caption, d=d) or True)
    monkeypatch.setattr(fb, "mark_facebook", lambda repo, hf, vid="": marks.append(hf))
    assert fb.publish_one("2026-12-22-haile-selassie-geneve-1936")
    assert sent["cfg"]["page_id_env"] == "FB_PAGE_ID_FRONTIERES" and sent["url"].endswith("Sifflé_à_Genève.mp4")
    assert sent["title"].startswith("Sifflé") and sent["caption"] == "Légende #afrique" and sent["d"] == 75.0
    assert marks == ["frontieres-shorts/20261222_235900_Sifflé_à_Genève.mp4"]
    monkeypatch.setattr(fb, "_find_episode", lambda name: None)
    assert fb.publish_one("inconnu") is False


def test_vrai_episode_trouve():
    assert fb._find_episode("2026-12-22-haile-selassie-geneve-1936").startswith("frontieres-shorts/")
    assert fb.channel_for("frontieres-shorts/x.mp4") == "frontieres_shorts"


def test_adresse_sans_accents():
    u = "https://huggingface.co/datasets/s/A/resolve/main/frontieres-shorts/2026_Sifflé_à_Genève_l_empereur_d_Éthiopie.mp4"
    out = fb.ascii_url(u)
    assert out.isascii() and "Sifll" not in out and "Siffl%C3%A9" in out
    assert fb.ascii_url(out) == out                         # déjà encodée : inchangée
