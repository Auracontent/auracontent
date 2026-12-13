"""Le titre YouTube et le premier commentaire partent dans platformSpecificData (champ documenté par Zernio)."""
from auracontent.services.publishing import zernio


class _Resp:
    status_code = 201
    text = "{}"


def _capture(monkeypatch):
    sent = {}
    monkeypatch.setattr(zernio.requests, "post", lambda url, headers, json, timeout: sent.update(json) or _Resp())
    return sent


def test_youtube_title_and_first_comment(monkeypatch):
    sent = _capture(monkeypatch)
    ok = zernio.publish_to_platform("youtube", "acc", "https://v.mp4", "Champtoceaux (Maine-et-Loire) : la ville rasée",
                                    "🏰💥 Légende avec emoji\n#histoire", "key", first_comment="📍 Dis-moi ta ville")
    assert ok
    data = sent["platforms"][0]["platformSpecificData"]
    assert data["title"] == "Champtoceaux (Maine-et-Loire) : la ville rasée"
    assert data["firstComment"] == "📍 Dis-moi ta ville"
    assert sent["youtubeSettings"]["title"] == data["title"]


def test_youtube_title_capped_and_no_empty_comment(monkeypatch):
    sent = _capture(monkeypatch)
    zernio.publish_to_platform("youtube", "acc", "u", "x" * 150, "c", "key", first_comment="  ")
    data = sent["platforms"][0]["platformSpecificData"]
    assert len(data["title"]) == 100 and "firstComment" not in data


def test_tiktok_unchanged(monkeypatch):
    sent = _capture(monkeypatch)
    zernio.publish_to_platform("tiktok", "acc", "u", "t", "c", "key", first_comment="ignored")
    assert "platformSpecificData" not in sent["platforms"][0]
    assert sent["tiktokSettings"]["privacy_level"] == "PUBLIC_TO_EVERYONE"


def test_youtube_champs_de_la_chaine(monkeypatch):
    sent = _capture(monkeypatch)
    zernio.publish_to_platform("youtube", "acc", "u", "Titre", "c", "key",
                               youtube={"categoryId": "27", "containsSyntheticMedia": True})
    data = sent["platforms"][0]["platformSpecificData"]
    assert data["categoryId"] == "27" and data["containsSyntheticMedia"] is True and data["title"] == "Titre"
