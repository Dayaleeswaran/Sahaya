from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.channels.whatsapp import WhatsApp
from app.logging_config import service_logging
from app.routes import whatsapp
from app.runtime import health_response, voice_warmup
from app.settings import WhatsAppSettings, log_directory, service_enabled


def create_app(
    settings: WhatsAppSettings | None = None, *, enabled: bool | None = None, log_dir: Path | None = None
) -> FastAPI:
    enabled = service_enabled("WHATSAPP") if enabled is None else enabled
    log_dir = log_directory() if log_dir is None else log_dir

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        with service_logging(log_dir, "whatsapp"):
            async with AsyncExitStack() as stack:
                app.state.whatsapp = None
                if enabled:
                    adapter = await stack.enter_async_context(WhatsApp.open(settings or WhatsAppSettings.from_env()))
                    app.state.whatsapp = adapter
                    if adapter is not None:
                        await stack.enter_async_context(voice_warmup())
                yield

    app = FastAPI(title="Sahaya WhatsApp", lifespan=lifespan)

    @app.get("/health")
    async def health(request: Request) -> JSONResponse:
        state = "disabled"
        if enabled:
            state = "ready" if request.app.state.whatsapp else "unconfigured"
        return health_response("whatsapp", state)

    app.include_router(whatsapp.router)
    return app


app = create_app()
