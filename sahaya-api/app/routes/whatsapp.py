from json import JSONDecodeError

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse
from loguru import logger

from app.channels.whatsapp import WhatsApp

router = APIRouter(tags=["whatsapp"])
log = logger.bind(service="whatsapp")


@router.get("/whatsapp", response_class=PlainTextResponse)
async def verify(request: Request) -> str:
    adapter: WhatsApp | None = request.app.state.whatsapp
    if adapter is None:
        raise HTTPException(503, "WhatsApp is disabled")
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and adapter.verify_token(params.get("hub.verify_token", "")):
        log.info("WhatsApp webhook verified")
        return params.get("hub.challenge", "")
    raise HTTPException(403, "Verification failed")


@router.post("/whatsapp")
async def webhook(request: Request) -> dict[str, str]:
    adapter: WhatsApp | None = request.app.state.whatsapp
    if adapter is None:
        raise HTTPException(503, "WhatsApp is disabled")
    if not adapter.signature_ok(await request.body(), request.headers.get("x-hub-signature-256", "")):
        log.warning("Rejected WhatsApp webhook with an invalid signature")
        raise HTTPException(403, "Invalid signature")
    try:
        body = await request.json()
    except (JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(400, "Expected a JSON object") from None
    if not isinstance(body, dict):
        raise HTTPException(400, "Expected a JSON object")
    return {"status": adapter.dispatch(body)}
