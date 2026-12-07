import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from loguru import logger

from app.logging_config import service_logging
from app.runtime import health_response, voice_warmup
from app.settings import TelegramSessionError, log_directory, service_enabled

telegram_log = logger.bind(service="telegram")


@asynccontextmanager
async def telegram_connection(enabled: bool):
    if not enabled:
        telegram_log.info("Telegram is disabled")
        yield "disabled"
        return

    adapter = None
    status = "unavailable"
    try:
        # Telegram dependencies are only needed when this channel is enabled.
        from app.channels.telegram import Telegram

        adapter = Telegram()
        await asyncio.wait_for(adapter.start(), timeout=20)
        status = "ready"
    except ModuleNotFoundError:
        telegram_log.error("Telegram dependencies are missing; install the API requirements")
    except (KeyError, ValueError):
        telegram_log.error("Set TG_API_ID and TG_API_HASH before enabling Telegram")
    except TelegramSessionError as error:
        telegram_log.error("{}", error)
    except RuntimeError:
        telegram_log.error("Telegram could not start; verify the saved session and run the login if needed")
    except Exception as error:
        telegram_log.error("Telegram startup failed ({})", type(error).__name__)

    try:
        if adapter is not None and status == "unavailable":
            await _close_telegram(adapter)
            adapter = None
        yield status
    finally:
        if adapter is not None:
            await _close_telegram(adapter)


async def _close_telegram(adapter):
    try:
        await asyncio.wait_for(adapter.close(), timeout=15)
    except Exception as error:
        telegram_log.error("Telegram shutdown failed ({})", type(error).__name__)


def create_app(*, enabled: bool | None = None, log_dir: Path | None = None) -> FastAPI:
    enabled = service_enabled("TELEGRAM") if enabled is None else enabled
    log_dir = log_directory() if log_dir is None else log_dir

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        with service_logging(log_dir, "telegram"):
            async with telegram_connection(enabled) as state:
                app.state.channel = state
                if state == "ready":
                    async with voice_warmup():
                        yield
                else:
                    yield

    app = FastAPI(title="Sahaya Telegram", lifespan=lifespan)

    @app.get("/health")
    async def health(request: Request) -> JSONResponse:
        return health_response("telegram", request.app.state.channel)

    return app


app = create_app()
