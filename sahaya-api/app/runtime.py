from contextlib import asynccontextmanager

from fastapi.responses import JSONResponse

from app.tasks import BackgroundTasks


def health_response(service: str, state: str) -> JSONResponse:
    ready = state == "ready"
    return JSONResponse(
        {"status": "ok" if ready else "unavailable", "service": service, "state": state},
        status_code=200 if ready else 503,
    )


@asynccontextmanager
async def voice_warmup():
    from app.services.voice import gemini

    tasks = BackgroundTasks()
    tasks.start(gemini.keep_warm(), service="voice", name="Voice credential warmup")
    try:
        yield
    finally:
        await tasks.close()
