"""Gemini client for standalone vision workflows."""

import asyncio
import os

import httpx
from google import genai
from google.genai import errors, types
from loguru import logger
from pydantic import BaseModel, ValidationError

from .errors import VisionError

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


async def generate(parts: list, schema: type[BaseModel]) -> BaseModel:
    model = os.getenv("VISION_MODEL", os.getenv("CHAT_MODEL", "gemini-3.5-flash-lite"))
    try:
        response = await asyncio.wait_for(
            get_client().aio.models.generate_content(
                model=model,
                contents=parts,
                config=types.GenerateContentConfig(
                    temperature=0,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            ),
            timeout=45,
        )
        return schema.model_validate_json(response.text or "")
    except (errors.APIError, httpx.HTTPError, KeyError, TimeoutError, ValidationError, ValueError) as exc:
        logger.bind(service="vision").warning(
            "Vision request failed ({}, status={})", type(exc).__name__, getattr(exc, "code", None)
        )
        raise VisionError("Document analysis is temporarily unavailable. Please try again.", 502) from None
