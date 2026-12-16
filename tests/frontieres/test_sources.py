"""Sources d'archives en plus de Commons : The Met (Open Access CC0) et Library of Congress (sans restriction connue)."""
import io
import json

import pytest
from PIL import Image

from auracontent.channels.frontieres import commons, sources


class Resp:
    def __init__(self, status=200, data=None, content=b"", headers=None):
        self.status_code, self._data, self.content, self.headers = status, data, content, headers or {}

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise sources.requests.HTTPError(str(self.status_code))


def _jpeg():
    b = io.BytesIO(); Image.new("RGB", (40, 30), (120, 90, 60)).save(b, "JPEG"); return b.getvalue()


MET_OK = {"objectID": 1, "isPublicDomain": True, "primaryImage": "https://images.metmuseum.org/a.jpg",
          "title": "Figure royale", "objectDate": "19e siècle", "culture": "Fon", "objectURL": "https://met/1"}
MET_NO = {**MET_OK, "isPublicDomain": False}
LOC_OK = {"item": {"title": "Dahomey, 1890", "rights_advisory": ["No known restrictions on publication."],
                   "image_url": ["https://tile.loc.gov/a/small.jpg#h=150", "https://tile.loc.gov/a/big.jpg#h=1024"]}}
LOC_NO = {"item": {"title": "x", "rights_advisory": ["Rights status not evaluated."], "image_url": ["https://t/x.jpg"]}}


def fake_get(routes):
    def get(url, params=None, **kw):
        for key, resp in routes.items():
            if key in url:
                return resp
        raise AssertionError(f"URL inattendue : {url}")
    return get


def test_met_et_loc_licence_verifiee(monkeypatch):
    monkeypatch.setattr(sources.requests, "get", fake_get({"/objects/1": Resp(data=MET_OK), "/objects/2": Resp(data=MET_NO),
                                                            "/item/ok": Resp(data=LOC_OK), "/item/no": Resp(data=LOC_NO)}))
    m = sources.info("met:1")
    assert m["url"].endswith("a.jpg") and "CC0" in m["license"] and m["author"] == "Fon"
    loc = sources.info("loc:ok")
    assert loc["url"] == "https://tile.loc.gov/a/big.jpg" and "No known restrictions" in loc["license"]
    with pytest.raises(sources.NotFree):
        sources.info("met:2")
    with pytest.raises(sources.NotFree):
        sources.info("loc:no")


def test_fetch_melange_les_sources(tmp_path, monkeypatch):
    ep = tmp_path / "ep"; ep.mkdir()
    (ep / "plan.json").write_text(json.dumps({"images": {"statue": "met:1", "photo": "loc:ok", "refus": "met:2"}}))
    routes = {"/objects/1": Resp(data=MET_OK), "/objects/2": Resp(data=MET_NO), "/item/ok": Resp(data=LOC_OK),
              "images.metmuseum.org": Resp(content=_jpeg(), headers={"content-type": "image/jpeg"}),
              "tile.loc.gov": Resp(content=_jpeg(), headers={"content-type": "image/jpeg"})}
    monkeypatch.setattr(sources.requests, "get", fake_get(routes))
    monkeypatch.setattr(commons.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="refus.*Open Access"):
        commons.fetch(ep)                                   # le document non libre bloque l'épisode
    credits = json.loads((ep / "img" / "credits.json").read_text())
    assert (ep / "img" / "statue.jpg").exists() and (ep / "img" / "photo.jpg").exists()
    assert credits["statue"]["name"].startswith("Figure royale") and "CC0" in credits["statue"]["license"]
    assert not (ep / "img" / "refus.jpg").exists()


CMA_OK = {"data": {"id": 7, "share_license_status": "CC0", "title": "Tabouret royal", "creation_date": "1800s",
                   "culture": ["Chokwe"], "url": "https://www.clevelandart.org/art/1",
                   "images": {"web": {"url": "https://cma/w.jpg"}, "print": {"url": "https://cma/p.jpg"}}}}
CMA_NO = {"data": {**CMA_OK["data"], "share_license_status": "Copyrighted"}}
AIC_OK = {"data": {"id": 9, "is_public_domain": True, "image_id": "abc", "title": "Masque", "date_display": "1900",
                   "place_of_origin": "Mali"}}
AIC_NO = {"data": {**AIC_OK["data"], "is_public_domain": False}}


def test_cleveland_et_chicago_licence_verifiee(monkeypatch):
    monkeypatch.setattr(sources.requests, "get", fake_get({"artworks/7": Resp(data=CMA_OK), "artworks/8": Resp(data=CMA_NO),
                                                            "v1/artworks/9": Resp(data=AIC_OK),
                                                            "v1/artworks/10": Resp(data=AIC_NO)}))
    c = sources.info("cma:7")
    assert c["url"] == "https://cma/p.jpg" and "CC0" in c["license"] and c["author"] == "Chokwe"
    a = sources.info("aic:9")
    assert a["url"].startswith("https://www.artic.edu/iiif/2/abc/full/") and a["author"] == "Mali"
    with pytest.raises(sources.NotFree):
        sources.info("cma:8")
    with pytest.raises(sources.NotFree):
        sources.info("aic:10")
    assert all(sources.is_external(x) for x in ("cma:7", "aic:9"))
