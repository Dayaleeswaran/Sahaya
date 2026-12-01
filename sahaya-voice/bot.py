"""Sahaya voice bot: Pipecat + Gemini Live.

Run:  python bot.py      then open http://localhost:7860 and click Connect.
"""

import os

from dotenv import load_dotenv
from loguru import logger
from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService
from pipecat.services.google.gemini_live.vertex.llm import GeminiLiveVertexLLMService

from prompt import SYSTEM_INSTRUCTION

load_dotenv(override=True)


def make_llm():
    """Vertex AI (billed to the GCP project credits) by default; AI Studio key as a backup."""
    voice = os.getenv("GEMINI_VOICE", "Zephyr")
    model = os.getenv("GEMINI_MODEL")  # optional override
    # language=None lets the model follow the caller's language instead of forcing en-US.
    use_vertex = os.getenv("USE_VERTEX", "true").lower() == "true"

    if use_vertex:
        settings = GeminiLiveVertexLLMService.Settings(voice=voice, language=None)
        if model:
            settings.model = model
        project = os.environ["GOOGLE_CLOUD_PROJECT"]
        location = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
        logger.info(f"Gemini Live via Vertex AI: project={project} location={location}")
        return GeminiLiveVertexLLMService(
            project_id=project,
            location=location,
            system_instruction=SYSTEM_INSTRUCTION,
            settings=settings,
        )

    settings = GeminiLiveLLMService.Settings(voice=voice, language=None)
    if model:
        settings.model = model
    logger.info("Gemini Live via AI Studio API key (free tier)")
    return GeminiLiveLLMService(
        api_key=os.environ["GOOGLE_API_KEY"],
        system_instruction=SYSTEM_INSTRUCTION,
        settings=settings,
    )
