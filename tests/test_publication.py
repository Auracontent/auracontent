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
