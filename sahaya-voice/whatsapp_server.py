"""Sahaya on WhatsApp: one webhook for both calls and text chat.


Run:  python whatsapp_server.py      (listens on WHATSAPP_PORT, default 7861)
Meta webhook callback URL:  https://<ngrok-host>/whatsapp   (subscribe to "messages" and "calls")
"""

import asyncio
import hashlib
import hmac
import os
import sys
from contextlib import asynccontextmanager

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import aiohttp
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from loguru import logger


load_dotenv(override=True)

TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")
VERIFY_TOKEN = os.getenv("WHATSAPP_WEBHOOK_VERIFICATION_TOKEN", "")
GRAPH_URL = f"https://graph.facebook.com/{os.getenv('WHATSAPP_API_VERSION', 'v25.0')}"

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    missing = [n for n, v in {
        "WHATSAPP_TOKEN": TOKEN,
        "WHATSAPP_PHONE_NUMBER_ID": PHONE_NUMBER_ID,
        "WHATSAPP_APP_SECRET": APP_SECRET,
        "WHATSAPP_WEBHOOK_VERIFICATION_TOKEN": VERIFY_TOKEN,
    }.items() if not v]
    if missing:
        logger.warning(f"Missing in .env: {', '.join(missing)} — webhook will not work until they are set")

    async with aiohttp.ClientSession() as session:
        state["session"] = session
        logger.info("Sahaya WhatsApp server ready")
        yield


app = FastAPI(lifespan=lifespan)


# ---------- webhook verification (Meta calls this once when you save the callback URL) ----------
@app.get("/whatsapp")
async def verify(request: Request):
    p = request.query_params
    if p.get("hub.mode") == "subscribe" and VERIFY_TOKEN and p.get("hub.verify_token") == VERIFY_TOKEN:
        logger.info("Webhook verified by Meta")
        return PlainTextResponse(p.get("hub.challenge", ""))
    raise HTTPException(status_code=403, detail="Verification failed")


def _signature_ok(raw_body: bytes, header: str | None) -> bool:
    if not APP_SECRET or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


# ---------- incoming events ----------
@app.post("/whatsapp")
async def whatsapp_webhook(request: Request):
    raw = await request.body()
    if not _signature_ok(raw, request.headers.get("x-hub-signature-256")):
        logger.warning("Rejected webhook: bad or missing signature")
        raise HTTPException(status_code=403, detail="Invalid signature")

    body = await request.json()
    if body.get("object") != "whatsapp_business_account":
        return {"status": "ignored"}

    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            field, value = change.get("field"), change.get("value", {})
            logger.info(f"Received WhatsApp {field} event")
    # Answer Meta quickly; the work continues in the background tasks above.
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("WHATSAPP_PORT", "7861")))
