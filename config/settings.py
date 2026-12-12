# config/settings.py : réglages communs aux deux chaînes (mystery, finance)
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"

# Modèles TTS Gemini essayés dans l'ordre (quotas séparés par modèle, mêmes voix Orus, Achird...)
GEMINI_TTS_MODELS = ["gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"]
