from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

from app.channels.web import WebCalls, chromium_dtls_compatibility
from app.logging_config import service_logging
from app.routes import officer, vision, web
from app.runtime import health_response, voice_warmup
from app.settings import WebSettings

log = logger.bind(service="api")


def create_app(settings: WebSettings | None = None) -> FastAPI:
    settings = settings or WebSettings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        with service_logging(settings.log_dir, "api", components=("web", "voice", "vision")):
            if not settings.enabled:
                log.info("Sahaya API is disabled")
                yield
                return

            async with chromium_dtls_compatibility(), voice_warmup():
                app.state.web_calls = WebCalls()
                log.info("Sahaya API is ready")
                try:
                    yield
                finally:
                    log.info("Sahaya API is shutting down")
                    await app.state.web_calls.close()

    app = FastAPI(title="Sahaya API", lifespan=lifespan)

    @app.get("/api/health")
    async def health() -> JSONResponse:
        return health_response("api", "ready" if settings.enabled else "disabled")

    if not settings.enabled:
        return app

    app.include_router(web.router)
    app.include_router(vision.router)
    app.include_router(officer.router)

    index = settings.web_dist / "index.html"

    @app.get("/simulator", include_in_schema=False)
    async def redirect_simulator(request: Request) -> RedirectResponse:
        target = request.url.replace(path="/assistant")
        return RedirectResponse(target.path + (f"?{target.query}" if target.query else ""), status_code=308)

    @app.get("/officer", include_in_schema=False)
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
