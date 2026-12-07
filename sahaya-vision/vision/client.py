"""Gemini client for standalone vision workflows."""

import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

_ROOT = Path(__file__).resolve().parents[2]
for _env_path in (_ROOT / "sahaya-api" / ".env", _ROOT / "sahaya-voice" / ".env"):
    if _env_path.is_file():
        load_dotenv(_env_path, override=False)
        break
else:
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
