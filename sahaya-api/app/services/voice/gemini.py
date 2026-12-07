"""Gemini Live setup, credential caching, and voice warmup."""

import asyncio
import datetime
import os
import ssl
import threading

import certifi
from loguru import logger as base_logger
from pipecat.services.google.gemini_live.llm import GeminiLiveLLMService
from pipecat.services.google.gemini_live.vertex.llm import GeminiLiveVertexLLMService
from pipecat.services.google.utils import _vertex_credentials

from app.services.prompt import SYSTEM_INSTRUCTION

logger = base_logger.bind(service="voice")


# ---- Fast call start ------------------------------------------------------------------------------------------------
# Pipecat fetches a fresh Google access token for EVERY call (~3 s, and it blocks the event loop, so other calls stall
# too). The token lasts an hour, so keep one and reuse it; refresh only when it is close to expiring.
_creds = None
_creds_lock = threading.Lock()


def _cached_vertex_credentials(credentials=None, credentials_path=None):
    global _creds
    with _creds_lock:
        fresh_enough = (_creds is not None and _creds.valid and _creds.expiry is not None
                        and _creds.expiry - datetime.datetime.now(datetime.UTC).replace(tzinfo=None)
                        > datetime.timedelta(minutes=10))
        if not fresh_enough:
            _creds = _vertex_credentials(credentials, credentials_path)
        return _creds


class _CachedVertexVoice(GeminiLiveVertexLLMService):
    _get_credentials = staticmethod(_cached_vertex_credentials)


# The Google client also loads the certificate store twice for every new call (~2 s, also blocking the event loop).
# Load it once and give the same SSL context to every call.
_ssl_ctx = None
_ssl_lock = threading.Lock()


def _shared_ssl_ctx() -> ssl.SSLContext:
    global _ssl_ctx
    with _ssl_lock:
        if _ssl_ctx is None:
            _ssl_ctx = ssl.create_default_context(
                cafile=os.environ.get("SSL_CERT_FILE", certifi.where()),
                capath=os.environ.get("SSL_CERT_DIR"),
            )
        return _ssl_ctx


def _http_options() -> dict:
    return {"async_client_args": {"ssl": _shared_ssl_ctx()}}


def warm_up():
    """Get the Google token and certificates ready before the first call (call once at startup, e.g. in a thread)."""
    try:
        _shared_ssl_ctx()
        if os.getenv("USE_VERTEX", "true").lower() == "true" and os.getenv("GOOGLE_CLOUD_PROJECT"):
            _cached_vertex_credentials()
            logger.info("Vertex AI token ready")
    except Exception as error:
        logger.warning("Could not warm up voice authentication ({})", type(error).__name__)


async def keep_warm(every_secs: int = 20 * 60):
    """Keep the token fresh in the background so no call has to wait for it."""
    while True:
        await asyncio.to_thread(warm_up)
        await asyncio.sleep(every_secs)


def make_llm(tools=None):
    """Vertex AI (billed to the GCP project credits) by default; AI Studio key as a backup.
    The tools are given to the service itself (not only the context): tools arriving later in the context make the
    Gemini Live session disconnect and connect again, which delayed the greeting by ~2.5 s."""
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
        logger.info(f"Gemini Live via Vertex AI in {location}")
        llm = _CachedVertexVoice(
            project_id=project,
            location=location,
            system_instruction=SYSTEM_INSTRUCTION,
            tools=tools,
            settings=settings,
            http_options=_http_options(),
        )
    else:
        settings = GeminiLiveLLMService.Settings(voice=voice, language=None)
        if model:
            settings.model = model
        logger.info("Gemini Live via AI Studio API key (free tier)")
        llm = GeminiLiveLLMService(
            api_key=os.environ["GOOGLE_API_KEY"],
            system_instruction=SYSTEM_INSTRUCTION,
            tools=tools,
            settings=settings,
            http_options=_http_options(),
        )
    # Pipecat connects to Gemini during setup but registers the tool handlers only later, at start. Registering them
    # now makes the first connection carry the full system instruction (incl. Pipecat's note on background tools), so
    # the session is not dropped and reopened (~2.5 s) just before the greeting.
    llm._sync_registered_tool_handlers(None)
    return llm
