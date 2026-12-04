"""Shared Gemini client for sahaya-vision, matching sahaya-voice's auth pattern."""

import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# Load sahaya-voice/.env by default if present, or local .env
_VOICE_ENV = Path(__file__).resolve().parents[2] / "sahaya-voice" / ".env"
if _VOICE_ENV.exists():
    load_dotenv(_VOICE_ENV, override=False)
load_dotenv(override=False)

DEFAULT_VISION_MODEL = os.getenv("VISION_MODEL", os.getenv("CHAT_MODEL", "gemini-3.5-flash-lite"))

_client: genai.Client | None = None


def get_client() -> genai.Client:
    """Return a singleton Gemini client using Vertex AI ADC or an AI Studio API key."""
    global _client
    if _client is None:
        if os.getenv("USE_VERTEX", "true").lower() == "true":
            _client = genai.Client(
                vertexai=True,
                project=os.environ["GOOGLE_CLOUD_PROJECT"],
                location=os.getenv("VISION_LOCATION", os.getenv("CHAT_LOCATION", "global")),
            )
        else:
            _client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    return _client
