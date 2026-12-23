"""Sources libres en plus (sources_plus.py) : seules les licences libres passent, une clé absente ne bloque rien."""
import pytest

from auracontent.channels.frontieres import sources, sources_plus as P


class R:
    def __init__(self, d): self.d = d
    def raise_for_status(self): pass
    def json(self): return self.d


def test_flickr_refuse_une_licence_non_commerciale(monkeypatch):
    monkeypatch.setenv("FLICKR_API_KEY", "k")
    def get(url, params=None, **kw):
        if params["method"] == "flickr.photos.getInfo":
            return R({"stat": "ok", "photo": {"license": params["photo_id"], "owner": {"nsid": "n", "realname": "TNA"},
                                               "title": {"_content": "Accra 1957"}}})
        return R({"stat": "ok", "sizes": {"size": [{"width": 500, "height": 400, "source": "s"},
                                                    {"width": 3000, "height": 2000, "source": "big"}]}})
    monkeypatch.setattr(P.requests, "get", get)
    m = sources.info("flickr:7")                        # « No known copyright restrictions » (Flickr Commons)
    assert m["url"] == "big" and "Flickr Commons" in m["license"]
    with pytest.raises(sources.NotFree):
        sources.info("flickr:2")                        # CC BY-NC : interdit sur une chaîne monétisée


def test_smithsonian_cc0_seulement(monkeypatch):
    def row(access):
        return {"response": {"title": "Masque", "content": {"descriptiveNonRepeating": {
            "metadata_usage": {"access": access}, "record_link": "p",
            "online_media": {"media": [{"type": "Images", "content": "https://ids.si.edu/ids/deliveryService?id=X",
                                        "usage": {"access": access}}]}}}}}
    monkeypatch.setattr(P.requests, "get", lambda *a, **k: R(row("CC0")))
    assert sources.info("si:abc")["url"].endswith("&max=4000")
    monkeypatch.setattr(P.requests, "get", lambda *a, **k: R(row("Usage conditions apply")))
    with pytest.raises(sources.NotFree):
        sources.info("si:abc")


def test_nara_unrestricted_seulement(monkeypatch):
    monkeypatch.setenv("NARA_API_KEY", "k")
    def rec(status):
        return {"body": {"hits": {"hits": [{"_source": {"record": {
            "naId": 1, "title": "Nkrumah visit", "useRestriction": {"status": status},
            "digitalObjects": [{"objectUrl": "https://x/y.mp4", "objectType": "video/mp4", "objectFileSize": 9}]}}}]}}}
    monkeypatch.setattr(P.requests, "get", lambda *a, **k: R(rec("Unrestricted")))
    assert P.nara_info("1", "video")["url"].endswith(".mp4")
    monkeypatch.setattr(P.requests, "get", lambda *a, **k: R(rec("Restricted - Fully")))
    with pytest.raises(P.NotFree):
        P.nara_info("1", "video")


def test_cle_absente_ne_bloque_pas(monkeypatch):
    monkeypatch.delenv("FLICKR_API_KEY", raising=False); monkeypatch.delenv("NARA_API_KEY", raising=False)
    monkeypatch.setattr(P, "search_si", lambda q, n: [])
    assert P.search_images("Accra", 3) == []
