"""Bibliothèque Kennedy (jfk.py) : seules les notices « Public Domain » passent, et seulement ses propres fichiers."""
import pytest

from auracontent.channels.frontieres import films, films_libres, jfk, lint, paroles

SON = "https://static.jfklibrary.org/77756v.mp3?filename=JFKWHA-082-001-AU_WR.mp3&amp;odc=2026"
FILM = "https://customer-x.cloudflarestream.com/380f/downloads/default.mp4?filename=USG-01-L-MI_WR.mp4"


def _page(statut, *liens):
    return ("<h1>Archives</h1><h1>Visite</h1>" + "".join(f'<a href="{x}">Download</a>' for x in liens)
            + f"<dt>Copyright Status</dt><dd>{statut}</dd><p>documents are in the public domain</p>")


@pytest.fixture
def site(monkeypatch):
    def poser(page, codes=(200,)):
        vus, suite = [], iter(codes)

        class R:
            text = page

            def __init__(self, url): self.url, self.status_code = url, next(suite)
            def raise_for_status(self): assert self.status_code == 200
        monkeypatch.setattr(jfk.requests, "get", lambda url, **k: vus.append(url) or R(url))
        return vus
    return poser


def test_son_et_film_libres(site):
    site(_page("Public Domain", SON))
    m = paroles.jfk_media("JFKWHA-082-001")
    assert m["url"] == SON.replace("&amp;", "&") and m["license"].startswith("Public domain")
    vus = site(_page("Public Domain", FILM), codes=(404, 200))
    m = films_libres.info("jfk:USG-01-L")
    assert films.check("jfk:USG-01-L", m) == [] and films.sources_for(m) == [FILM] and len(vus) == 2
    assert films_libres.is_external("jfk:USG-01-L")
    site(_page("Public Domain", FILM))
    assert paroles.media_url("jfk:USG-01-L") == FILM                    # le son du film s'écoute aussi


@pytest.mark.parametrize("statut", ["Copyrighted", "Undetermined", "", "Not in the Public Domain"])
def test_droits_refuses(site, statut):
    """La phrase générale sur le domaine public, plus bas dans la notice, ne suffit pas."""
    site(_page(statut, SON, FILM), codes=(200, 200))
    with pytest.raises(paroles.NotUsable, match="droits"):
        paroles.jfk_media("X-1234")
    assert films.check("jfk:X-1234", jfk.info("X-1234"))


def test_fichier_d_un_autre_site_ou_identifiant_etrange(site):
    site(_page("Public Domain", "https://exemple.com/a.mp3", "https://fauxjfklibrary.org/a.mp3"))
    with pytest.raises(paroles.NotUsable, match="ni son ni film"):
        paroles.jfk_media("X-1234")
    with pytest.raises(paroles.NotUsable):
        paroles.jfk_media("../../x?y=1")


def test_lint_accepte_la_source():
    p = {"paroles": {"k": {"jfk": "JFKWHA-082-001", "qui": "Kennedy", "titre": "Président"}},
         "lines": [{"text": "a"}, {"parole": "k", "start": 1, "end": 5, "text": "x"}]}
    out = []
    lint.err_paroles(p, lambda k, m: out.append(m))
    assert not any("ni « file »" in m for m in out)
