"""Voice-note replies: turn a chat answer into a short spoken OGG/Opus voice note (Gemini text-to-speech).

Local test:  python -m app.services.voice.replies "කරුණාකර ඔබේ පොලිස් වාර්තාව රැගෙන එන්න."   (writes reply.ogg)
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

from app.services.chat import _get_client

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


async def _synthesize(text: str) -> bytes | None:
    """PCM16 mono at TTS_RATE, or None."""
    response = await _get_client().aio.models.generate_content(
        model=os.getenv("TTS_MODEL", "gemini-3.8-flash-tts"),
        contents=text,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=os.getenv("GEMINI_VOICE", "Zephyr"))
            )),
        ),
    )
    blob = response.candidates[0].content.parts[0].inline_data
    data = blob.data
    if "wav" in (blob.mime_type or ""):  # some TTS models return a WAV file instead of raw PCM
        with wave.open(io.BytesIO(data)) as w:
            if w.getframerate() != TTS_RATE or w.getnchannels() != 1:
                logger.warning(f"Unexpected TTS format {w.getframerate()} Hz x{w.getnchannels()}")
            data = w.readframes(w.getnframes())
    return data or None


def _to_ogg_opus(pcm: bytes, rate: int = TTS_RATE) -> bytes:
    """Encode PCM16 mono into an OGG/Opus file, the format Telegram uses for voice notes."""
    out = io.BytesIO()
    with av.open(out, mode="w", format="ogg") as container:
        stream = container.add_stream("libopus", rate=rate)
        stream.layout = "mono"
        samples = np.frombuffer(pcm, dtype=np.int16).reshape(1, -1)
        frame = av.AudioFrame.from_ndarray(samples, format="s16", layout="mono")
        frame.sample_rate = rate
        for packet in stream.encode(frame):
            container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)
    return out.getvalue()


async def speak(text: str) -> tuple[bytes, int] | None:
    """(OGG/Opus voice note, duration in seconds) for a chat answer, or None if it couldn't be made."""
    spoken = spoken_text(text)
    if not spoken:
        return None
    try:
        pcm = await asyncio.wait_for(_synthesize(spoken), timeout=float(os.getenv("TTS_TIMEOUT", "40")))
        if not pcm:
            return None
        return _to_ogg_opus(pcm), max(1, round(len(pcm) / 2 / TTS_RATE))
    except Exception as e:
        logger.warning("Voice reply skipped ({})", type(e).__name__)
        return None


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    result = asyncio.run(speak(" ".join(sys.argv[1:]) or "Please bring your police report and birth certificate."))
    if result:
        open("reply.ogg", "wb").write(result[0])
        print(f"reply.ogg written: {len(result[0])} bytes, {result[1]} s")
    else:
        print("no voice reply")
