import asyncio
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

from app.logging_config import service_logging
from app.settings import Settings, TelegramSessionError
from app.channels.web import WebCalls, chromium_dtls_compatibility
from app.channels.whatsapp import WhatsApp
from app.routes import vision, web, whatsapp
from app.services import voice
from app.tasks import BackgroundTasks

log = logger.bind(service="api")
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


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        with service_logging(settings.log_dir):
            async with AsyncExitStack() as stack:
                await stack.enter_async_context(chromium_dtls_compatibility())
                voice_tasks = BackgroundTasks()
                stack.push_async_callback(voice_tasks.close)
                voice_tasks.start(voice.keep_warm(), service="voice", name="Voice credential warmup")
                app.state.web_calls = WebCalls()
                stack.push_async_callback(app.state.web_calls.close)
                app.state.whatsapp = await stack.enter_async_context(WhatsApp.open(settings.whatsapp))
                app.state.telegram = await stack.enter_async_context(telegram_connection(settings.telegram_enabled))
                log.info("Sahaya API is ready")
                try:
                    yield
                finally:
                    log.info("Sahaya API is shutting down")

    app = FastAPI(title="Sahaya API", lifespan=lifespan)

    @app.get("/api/health")
    async def health(request: Request) -> dict[str, str]:
        return {
            "status": "ok",
            "whatsapp": "ready" if request.app.state.whatsapp else "disabled",
            "telegram": request.app.state.telegram,
        }

    app.include_router(web.router)
    app.include_router(vision.router)
    app.include_router(whatsapp.router)

    index = settings.web_dist / "index.html"

    @app.get("/simulator", include_in_schema=False)
    async def redirect_simulator(request: Request) -> RedirectResponse:
        target = request.url.replace(path="/assistant")
        return RedirectResponse(target.path + (f"?{target.query}" if target.query else ""), status_code=308)

    @app.get("/assistant", include_in_schema=False)
    async def assistant() -> FileResponse:
        if not index.is_file():
            raise HTTPException(503, "Build sahaya-web or open the Vite development server")
        return FileResponse(index)

    if index.is_file():
        # Mount after all API routes. StaticFiles only serves real assets and directory index pages.
        app.mount("/", StaticFiles(directory=settings.web_dist, html=True), name="web")
    return app


app = create_app()
