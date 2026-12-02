"""Sahaya WhatsApp text chat: Gemini + the same search_gov_kb tool the voice bot uses.

Local test:  python chat.py "mage NIC eka nathi una, mokada karanna one?"
"""

import asyncio
import logging
import os
import sys
from collections import defaultdict, deque

from dotenv import load_dotenv
from google import genai
from google.genai import types
from loguru import logger

from office import find_office
from prompt import CHAT_INSTRUCTION
from tools import search_gov_kb

load_dotenv(override=True)
# We keep our own per-user history, so the SDK's "use Chat for AFC" advice doesn't apply.
logging.getLogger("google_genai.models").setLevel(logging.ERROR)

MAX_TURNS = 10  # remembered user+assistant pairs per WhatsApp user
FALLBACK_REPLY = (
    "Sorry, I couldn't answer just now. Please try again in a minute, or contact your Divisional Secretariat."
)

_client: genai.Client | None = None
_history: dict[str, deque] = defaultdict(lambda: deque(maxlen=MAX_TURNS * 2))


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        if os.getenv("USE_VERTEX", "true").lower() == "true":
            _client = genai.Client(
                vertexai=True,
                project=os.environ["GOOGLE_CLOUD_PROJECT"],
                location=os.getenv("CHAT_LOCATION", "global"),
            )
        else:
            _client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    return _client


async def reply(user_id: str, text: str) -> str:
    """Answer one WhatsApp text message, keeping a short per-user history."""
    history = _history[user_id]
    contents = list(history) + [types.Content(role="user", parts=[types.Part(text=text)])]

    try:
        response = await _get_client().aio.models.generate_content(
            # flash-lite answers in seconds; gemini-3.8-flash was taking 1-2+ minutes per reply.
            model=os.getenv("CHAT_MODEL", "gemini-3.5-flash-lite"),
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=CHAT_INSTRUCTION,
                tools=[search_gov_kb, find_office],  # google-genai calls these Python functions automatically
            ),
        )
        answer = (response.text or "").strip() or FALLBACK_REPLY
    except Exception as e:
        logger.error(f"Chat model error: {e}")
        return FALLBACK_REPLY

    history.append(types.Content(role="user", parts=[types.Part(text=text)]))
    history.append(types.Content(role="model", parts=[types.Part(text=answer)]))
    return answer


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    question = " ".join(sys.argv[1:]) or "I lost my NIC. What should I do?"
    print(asyncio.run(reply("cli-test", question)))
