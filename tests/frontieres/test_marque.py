"""Avant les Frontières : moteur à elle (aucun lien avec mystery), habillage noir, blanc et rouge."""
import re
from pathlib import Path

from auracontent.channels.config import load_channel_config
from auracontent.channels.frontieres.timeline import with_brand
from config.settings import ASSETS_DIR

ROOT = Path(__file__).resolve().parents[2]
CHANNELS = ROOT / "auracontent" / "channels"


def test_chaines_independantes():
    """Chaque chaîne a son moteur : frontieres n'importe rien de mystery, mystery rien de frontieres."""
    for ch, other in (("frontieres", "mystery"), ("mystery", "frontieres"), ("finance", "mystery"), ("finance", "frontieres")):
        for f in (CHANNELS / ch).glob("*.py"):
            assert not re.search(rf"channels[./]{other}\b", f.read_text(encoding="utf-8")), f"{f} dépend de {other}"


def test_habillage_de_la_chaine():
    p = with_brand({"lines": []})
    assert p["brand"]["watermark"].startswith("frontieres/") and (ASSETS_DIR / p["brand"]["watermark"]).exists()
    assert (ASSETS_DIR / p["brand"]["titre_font"]).exists()
    assert p["brand"]["accent"] != [255, 212, 0]                     # jamais le jaune de « C'est arrivé ici »
    assert p["brand"]["surligne"] is True and p["end_sub"] == []          # carton final : le titre seul


def test_le_plan_l_emporte():
    q = with_brand({"brand": {"watermark_width": 150}, "end_sub": ["X"]})
    assert q["brand"]["watermark_width"] == 150 and q["end_sub"] == ["X"]


def test_polices_a_elle():
    fonts = ASSETS_DIR / "frontieres" / "fonts"
    for name in ("Archivo-Variable.ttf", "Montserrat-Variable.ttf", "Caladea-Bold.ttf"):
        assert (fonts / name).exists()


def test_ouverte_en_hebdo():
    assert load_channel_config("frontieres").get("enabled") is True     # ouverte le 13/12/2026 (tests/frontieres/test_hebdo.py)
