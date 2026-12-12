"""Habillage par chaîne du moteur d'archives : mystery inchangée, Le Trône Vide avec ses couleurs et son filigrane."""
from pathlib import Path

from auracontent.channels.config import load_channel_config
from auracontent.channels.mystery.timeline import channel_of, with_brand

ROOT = Path(__file__).resolve().parents[2]


def test_chaine_d_apres_le_dossier():
    assert channel_of(ROOT / "episodes" / "trone" / "essais" / "abomey-tresors-royaux") == "trone"
    assert channel_of(ROOT / "episodes" / "mystery" / "2026-12-11-joconde-volee") == "mystery"
    assert channel_of(Path("/tmp/x")) == "mystery"


def test_mystery_inchangee():
    plan = {"lines": []}
    assert with_brand(plan, "mystery") == plan                 # pas de section marque : jaune, blanc, Anton


def test_trone_habillage_et_plan_prioritaire():
    p = with_brand({"lines": []}, "trone")
    assert p["brand"]["watermark"].startswith("trone/") and p["brand"]["accent"] != [255, 212, 0]
    assert p["end_sub"][0].startswith("ABONNE-TOI")
    assert (ROOT / "assets" / p["brand"]["watermark"]).exists()
    assert (ROOT / "assets" / p["brand"]["titre_font"]).exists()
    q = with_brand({"brand": {"watermark_width": 150}, "end_sub": ["X"]}, "trone")
    assert q["brand"]["watermark_width"] == 150 and q["end_sub"] == ["X"]


def test_trone_coupee_tant_que_pas_ouverte():
    assert load_channel_config("trone").get("enabled") is False
