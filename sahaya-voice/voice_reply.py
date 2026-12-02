"""Voice-note replies: turn a chat answer into a short spoken OGG/Opus voice note (Gemini text-to-speech).

Local test:  python voice_reply.py "කරුණාකර ඔබේ පොලිස් වාර්තාව රැගෙන එන්න."   (writes reply.ogg)
"""

import asyncio
import io
import os
import re
import sys
import unicodedata
import wave

import av
import numpy as np
from google.genai import types
from loguru import logger

from chat import _get_client

TTS_RATE = 24000
MAX_SPOKEN_CHARS = 900  # a voice note of about one minute; the full details are in the text message


def spoken_text(text: str) -> str:
    """What to say out loud: no links, emoji, markdown or bullets; keeps words, numbers and phone numbers."""
    text = re.sub(r"https?://\S+", "", text)
    text = text.replace("*", "").replace("_", " ")
    text = re.sub(r"^\s*[•\-]\s*", "", text, flags=re.MULTILINE)
    text = "".join(c for c in text if unicodedata.category(c) not in ("So", "Cn") and not 0xFE00 <= ord(c) <= 0xFE0F)
    lines = [line.strip(" :") for line in text.splitlines() if line.strip(" :")]
    spoken = ". ".join(lines)
    spoken = re.sub(r"\s+", " ", re.sub(r"\.\s*\.", ".", spoken)).strip()
    if len(spoken) > MAX_SPOKEN_CHARS:
        spoken = spoken[:MAX_SPOKEN_CHARS].rsplit(" ", 1)[0] + "…"
    return spoken
