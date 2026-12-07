import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response
from loguru import logger
from pipecat.runner.utils import parse_telephony_websocket
from starlette.websockets import WebSocketState
from twilio.request_validator import RequestValidator

from app.channels.twilio import MEDIA_PATH, VOICE_PATH, connect_twiml, media_url, run_media
from app.logging_config import service_logging
from app.runtime import health_response, voice_warmup
from app.settings import TwilioSettings, log_directory, service_enabled

log = logger.bind(service="twilio")


def create_app(
    settings: TwilioSettings | None = None, *, enabled: bool | None = None, log_dir: Path | None = None
) -> FastAPI:
    settings = TwilioSettings.from_env() if settings is None else settings
    enabled = service_enabled("TWILIO") if enabled is None else enabled
    log_dir = log_directory() if log_dir is None else log_dir
    ready = enabled and settings.configured
    validator = RequestValidator(settings.auth_token) if ready else None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        with service_logging(log_dir, "twilio"):
            async with AsyncExitStack() as stack:
                if ready:
                    await stack.enter_async_context(voice_warmup())
                    log.info("Twilio voice service is ready")
                elif enabled:
                    log.error("Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_PUBLIC_BASE_URL (an HTTPS origin)")
                yield

    app = FastAPI(title="Sahaya Twilio", lifespan=lifespan)

    @app.get("/health")
    async def health() -> JSONResponse:
        return health_response("twilio", "ready" if ready else "unconfigured" if enabled else "disabled")

    @app.post(VOICE_PATH)
    async def incoming_voice(request: Request) -> Response:
        if validator is None:
            raise HTTPException(503, "Twilio is unavailable")
        signature = request.headers.get("x-twilio-signature")
        content_type = request.headers.get("content-type", "").split(";", 1)[0].lower()
        if not signature or content_type != "application/x-www-form-urlencoded":
            raise HTTPException(403, "Invalid Twilio signature")
        # Use the configured external URL so reverse proxy headers never affect authentication.
        callback_url = settings.public_base_url + VOICE_PATH
        if request.url.query:
            callback_url += "?" + request.url.query
        async with request.form() as form:
            if not validator.validate(callback_url, form, signature) or form.get("AccountSid") != settings.account_sid:
                raise HTTPException(403, "Invalid Twilio signature")
        return Response(connect_twiml(settings), media_type="application/xml")

    @app.websocket(MEDIA_PATH)
    async def media(websocket: WebSocket) -> None:
        signature = websocket.headers.get("x-twilio-signature")
        if validator is None or not signature or websocket.url.query:
            await websocket.close(code=1008)
            return

        # Twilio's WebSocket handshake can be signed using the HTTP upgrade URL.
        stream_urls = (media_url(settings), settings.public_base_url + MEDIA_PATH)
        if not any(validator.validate(url + suffix, {}, signature) for url in stream_urls for suffix in ("", "/")):
            log.warning("Rejected a Twilio Media Stream with an invalid signature")
            await websocket.close(code=1008)
            return

        await websocket.accept()
        close_code = 1000
        try:
            transport, call = await asyncio.wait_for(parse_telephony_websocket(websocket), timeout=10)
            if transport != "twilio" or not (call.call_id and call.stream_id):
                close_code = 1002
                return
            log.info("Twilio Media Stream connected")
            await run_media(websocket, settings, call)
        except WebSocketDisconnect:
            pass
        except (TimeoutError, ValueError, TypeError, KeyError):
            close_code = 1002
            log.warning("Twilio Media Stream could not complete its connection")
        except Exception as error:
            close_code = 1011
            log.error("Twilio call failed ({})", type(error).__name__)
        finally:
            if websocket.client_state is WebSocketState.CONNECTED and websocket.application_state is WebSocketState.CONNECTED:
                await websocket.close(code=close_code)

    return app


app = create_app()
