"""Films libres hors Commons : Internet Archive (collections libres), Library of Congress, Europeana."""
from auracontent.channels.frontieres import films, films_libres as fl


class R:
    def __init__(self, d): self.d = d
    def raise_for_status(self): pass
    def json(self): return self.d


def test_internet_archive_collection_libre(monkeypatch):
    d = {"metadata": {"title": "Ghana: A New Nation", "collection": ["universal_newsreels"], "creator": "Universal"},
         "files": [{"name": "nation.mp4", "format": "h.264", "height": "480", "width": "640", "length": "01:05"},
                   {"name": "nation.ogv", "format": "Ogg Video", "height": "300"}]}
    monkeypatch.setattr(fl.requests, "get", lambda *a, **k: R(d))
    m = fl.info("ia:1957-03-07_A_New_Nation")
    assert m["license"].startswith("Public domain") and m["height"] == 480 and m["duration"] == 65
    assert m["url"].endswith("/1957-03-07_A_New_Nation/nation.mp4") and films.check("ia:x", m) == []


def test_internet_archive_hors_collection_refuse(monkeypatch):
    d = {"metadata": {"title": "Clip", "collection": ["opensource_movies"]},
         "files": [{"name": "c.mp4", "format": "h.264", "height": "720", "length": "60"}]}
    monkeypatch.setattr(fl.requests, "get", lambda *a, **k: R(d))
    why = films.check("ia:clip", fl.info("ia:clip"))
    assert why and "non libre" in why[0]
    d["metadata"]["licenseurl"] = "http://creativecommons.org/licenses/by-nc/3.0/"
    assert films.check("ia:clip", fl.info("ia:clip"))
    d["metadata"]["licenseurl"] = "http://creativecommons.org/licenses/by-sa/4.0/"
    assert films.check("ia:clip", fl.info("ia:clip")) == []


def test_references_gardees_telles_quelles():
    assert fl.is_external("ia:x") and fl.is_external("loc:y") and fl.is_external("europeana:/1/z")
    assert not fl.is_external("File:x.webm")
