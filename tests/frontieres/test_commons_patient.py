"""Archives Commons : un refus « trop de requêtes » (429) fait attendre et réessayer, pas abandonner l'épisode."""
import io

from PIL import Image

from auracontent.channels.frontieres import commons


class Resp:
    def __init__(self, status, content=b"", headers=None):
        self.status_code, self.content, self.headers = status, content, headers or {}


def _jpeg():
    b = io.BytesIO(); Image.new("RGB", (40, 30), (120, 90, 60)).save(b, "JPEG"); return b.getvalue()


def test_429_attend_puis_reussit(tmp_path, monkeypatch):
    calls, sleeps = [], []
    answers = [Resp(429, headers={"Retry-After": "7"}), Resp(429), Resp(200, _jpeg(), {"content-type": "image/jpeg"})]
    monkeypatch.setattr(commons.requests, "get", lambda url, **kw: (calls.append(url), answers.pop(0))[1])
    monkeypatch.setattr(commons.time, "sleep", sleeps.append)
    assert commons._download("k", ["https://upload.wikimedia.org/a.jpg"], tmp_path / "k.jpg")
    assert (tmp_path / "k.jpg").exists() and len(calls) == 3 and sleeps == [7, commons.RETRIES[1]]


def test_404_adresse_suivante(tmp_path, monkeypatch):
    answers = {"https://a/x": Resp(404), "https://b/x": Resp(200, _jpeg(), {"content-type": "image/jpeg"})}
    monkeypatch.setattr(commons.requests, "get", lambda url, **kw: answers[url])
    monkeypatch.setattr(commons.time, "sleep", lambda s: None)
    assert commons._download("k", ["https://a/x", "https://b/x"], tmp_path / "k.jpg")
