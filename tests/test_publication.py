"""Publication : `enabled: false` coupe une chaîne (publish) ; mention fixe des légendes."""
from typing import ClassVar

import pytest
from auracontent.channels.config import channel_enabled
from auracontent.cli import publish



@pytest.fixture(autouse=True)
def finance_disabled(monkeypatch):
    """Le verrou est testé sur une finance désactivée, quelle que soit la valeur du YAML de la branche."""
    from auracontent.channels import config

    real = config.load_channel_config

    def load(name):
        cfg = dict(real(name))
        if name == "finance":
            cfg["enabled"] = False
        return cfg

    monkeypatch.setattr(config, "load_channel_config", load)
    monkeypatch.setattr(publish, "load_channel_config", load)

def test_disabled_flag_and_mystery_default():
    assert channel_enabled("mystery") is True          # pas de clé `enabled` : comportement inchangé
    assert channel_enabled("finance") is False         # (YAML simulé à enabled: false)


def test_mystery_has_no_enabled_key():
    from auracontent.channels.config import load_channel_config

    assert "enabled" not in load_channel_config("mystery")


class _Recorder:
    """Remplace LLMClient et GlobalBrain : enregistre les chaînes réellement lancées."""

    ran: ClassVar[list] = []

    def __init__(self, *a, **k):
        self.channels, self.usage = {}, {}

    @classmethod
    def create_default(cls):
        return cls()

    def run_channel(self, name, finalize=True):
        _Recorder.ran.append(name)
        return "script.json"

    def usage_report(self):
        return []


def test_publish_skips_disabled_channel(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("aucun accès réseau pour une chaîne coupée")

    monkeypatch.setattr(publish, "get_latest_video", boom)
    assert publish.publish_channel("finance") is True





def test_caption_footer_optional():
    from auracontent.services.publishing.caption import apply_caption_footer

    assert apply_caption_footer("Légende #a", None) == "Légende #a"
    footer = "Contenu pédagogique, pas un conseil en investissement."
    once = apply_caption_footer("Légende #a", footer)
    assert once.endswith(footer) and apply_caption_footer(once, footer) == once


def test_playlist_selon_le_sujet():
    """22/12/2026 : chaque Short de C'est arrivé ici entre dans la playlist de son sujet."""
    import yaml
    from auracontent.services.publishing.caption import choose_playlist
    rules = yaml.safe_load(open("config/channels/mystery.yaml", encoding="utf-8"))["publish"]["playlists"]
    pick = lambda title, cap="": choose_playlist(rules, title, cap)
    assert pick("Le maréchal Ney a été fusillé et il serait mort ailleurs") == "Condamnés, procès et erreurs judiciaires"
    assert pick("Napoléon n'a jamais vu son Arc de Triomphe terminé") == "Napoléon est passé par là"
    assert pick("11 novembre 1918, 10 h 45 : Augustin Trébuchon") == "La Grande Guerre près de chez toi"
    assert pick("Les droits de l'homme ont été votés dans un palais") == "La Révolution française"
    assert pick("Richelieu a perdu sa tête 178 ans dans la chapelle") == "Les rois ont dormi ici"
    assert pick("Le Grand Palais s'est allumé en rouge", "À Paris, en 1900…") == "Le Paris qu'on ne voit plus"
    assert pick("La vallée sauvage des Hiboux") == "Toutes les histoires de C'est arrivé ici"
    assert pick("Une histoire de château", "… #grandeguerreici") == "La Grande Guerre près de chez toi"   # hashtag d'abord


def test_ensure_playlist_liste_avant_de_creer(monkeypatch):
    from auracontent.services.publishing import zernio
    calls = []

    class R:
        def __init__(self, data): self.data = data
        def raise_for_status(self): pass
        def json(self): return self.data

    monkeypatch.setattr(zernio.requests, "get", lambda url, **k: (calls.append(("GET", url)), R({"playlists": [{"id": "PL1", "title": "Les rois ont dormi ici"}]}))[1])
    monkeypatch.setattr(zernio.requests, "post", lambda url, **k: (calls.append(("POST", k["json"]["title"])), R({"playlist": {"id": "PL2"}}))[1])
    assert zernio.ensure_playlist("Les Rois ont dormi ici", "acc", "key") == "PL1"     # trouvée : pas de création
    assert zernio.ensure_playlist("La Révolution française", "acc", "key") == "PL2"    # absente : créée une fois
    assert [c[0] for c in calls] == ["GET", "GET", "POST"]

    def boom(url, **k):
        raise zernio.requests.ConnectionError("down")
    monkeypatch.setattr(zernio.requests, "get", boom)
    assert zernio.ensure_playlist("X", "acc", "key") is None                           # jamais bloquant


def test_playlist_de_l_episode_frontieres():
    from auracontent.channels.frontieres.cli import playlist_of
    cfg = {"playlist_defaut": "Tous les documentaires"}
    assert playlist_of({"format": "long", "serie": {"nom": "Le Mali, du Mandé à l'empire"}, "collection": "Souverains"},
                       cfg) == "Le Mali, du Mandé à l'empire"
    assert playlist_of({"collection": "Souverains", "serie": {"nom": "X"}}, cfg) == "Souverains"     # Short : collection
    assert playlist_of({}, cfg) == "Tous les documentaires"


def test_video_choisie_a_la_main(monkeypatch):
    from auracontent.services.publishing import hf_storage
    files = ["frontieres/20261223_172000_Soundiata_Keïta_est_mort.mp4", "frontieres/20261223_193000_Lumumba___201_jours.mp4",
             "frontieres/20261216_154723_Soumaoro.mp4", "frontieres/20261216_154723_Soumaoro.publie"]

    class Api:
        def __init__(self, token=None): pass
        def list_repo_files(self, **k): return files
    monkeypatch.setattr(hf_storage, "HfApi", Api)
    assert "Soundiata" in hf_storage.get_named("r", "frontieres", "soundiata keita").path_in_repo
    import pytest
    with pytest.raises(RuntimeError):
        hf_storage.get_named("r", "frontieres", "Soumaoro")          # déjà publiée
