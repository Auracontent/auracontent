"""Tendances YouTube : les Shorts les plus vus de la niche, lus par le réalisateur avant chaque short."""
from datetime import UTC, datetime

from auracontent.services import tendances as T


class _Resp:
    def __init__(self, data):
        self._d = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._d


class _Session:
    def __init__(self):
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append(url.rsplit("/", 1)[-1])
        if url.endswith("/search"):
            return _Resp({"items": [{"id": {"videoId": v}} for v in ("a", "b", "c", "d")]})
        if url.endswith("/videos"):
            def v(i, title, views, dur, chan):
                return {"id": i, "snippet": {"title": title, "channelId": chan, "channelTitle": chan.upper(),
                                             "publishedAt": "2026-12-01T10:00:00Z"},
                        "statistics": {"viewCount": str(views), "likeCount": "10", "commentCount": "2"},
                        "contentDetails": {"duration": dur}}
            return _Resp({"items": [v("a", "La Joconde a été volée par un vitrier #shorts", 900000, "PT34S", "x"),
                                    v("b", "Le secret de la tour Eiffel que personne ne connaît", 2000000, "PT41S", "y"),
                                    v("c", "Autre vidéo de la même chaîne sur la France", 1500000, "PT30S", "y"),
                                    v("d", "Une vidéo longue de la France", 5000000, "PT4M2S", "z")]})
        return _Resp({"items": [{"id": "x", "statistics": {"subscriberCount": "5000"}},
                                {"id": "y", "statistics": {"subscriberCount": "800000"}}]})


def test_plus_populaire_d_abord_un_par_chaine_shorts_seulement():
    out = T.fetch({"requetes": ["histoire de France"]}, "cle", _Session(), datetime(2026, 12, 12, tzinfo=UTC))
    assert [x.video_id for x in out] == ["b", "a"]            # vues décroissantes ; c (même chaîne) et d (4 min) exclus
    assert out[1].title == "La Joconde a été volée par un vitrier" and out[1].duration_s == 34
    assert out[1].ratio == 180.0                              # 900 k vues pour 5 k abonnés


def test_sans_requete_rien():
    assert T.fetch({}, "cle", _Session()) == []


def test_transcription_vtt():
    vtt = ("WEBVTT\nKind: captions\nLanguage: fr\n\n00:00:00.000 --> 00:00:01.500\nLa Joconde n'était\n\n"
           "00:00:01.500 --> 00:00:03.000\nLa Joconde n'était\npas <c>une star</c>\n")
    assert T.vtt_to_text(vtt) == "La Joconde n'était pas une star"


def test_rapport(tmp_path):
    s = T.Short("a", "Titre de test pour la France", "Chaîne", 1_200_000, 50_000, 900, 10_000, 32, "2026-12-01")
    md = T.report("mystery", [s], {"a": "un deux trois quatre"}, {"a": tmp_path / "a.jpg"})
    assert "1,2 M vues" in md and "32 s" in md and "a.jpg" in md and "un deux trois" in md
    assert "Aucun Short retenu" in T.report("mystery", [], {}, {}, "⚠️ Pas de clé")


def test_sans_cle_le_rapport_le_dit(tmp_path, monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    assert T.main(["mystery", "--out", str(tmp_path)]) == 0
    assert "Pas de clé YOUTUBE_API_KEY" in (tmp_path / "tendances.md").read_text()


def test_le_workflow_prepare_les_tendances_avant_le_realisateur():
    import yaml
    from pathlib import Path
    wf = yaml.safe_load(Path(".github/workflows/generator_video.yml").read_text(encoding="utf-8"))
    for ch in ("mystery", "finance"):
        names = [s.get("name") for s in wf["jobs"][ch]["steps"]]
        assert names.index("Ce qui marche sur YouTube") < names.index("Claude réalise le short")
        prompt = next(s for s in wf["jobs"][ch]["steps"] if s.get("name") == "Claude réalise le short")["with"]["prompt"]
        assert f".tendances/{ch}/tendances.md" in prompt


def test_titres_anglais_ecartes():
    assert not T.in_language("How 400 men carved 60-foot faces into a mountain using dynamite")
    assert T.in_language("La France sur le toit du monde")
