"""Sahaya on WhatsApp: one webhook for both calls and text chat.

Calls    -> Pipecat WhatsAppClient -> the same voice bot as the web call (bot.py)
Messages -> chat.reply() -> sent back with the WhatsApp Cloud API

Run:  python whatsapp_server.py      (listens on WHATSAPP_PORT, default 7861)
Meta webhook callback URL:  https://<ngrok-host>/whatsapp   (subscribe to "messages" and "calls")
Channel preview (before Meta verification):  http://localhost:7861/simulator
"""

import asyncio
import hashlib
import hmac
import os
import sys
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import aiohttp
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger
from pipecat.runner.types import SmallWebRTCRunnerArguments
from pipecat.transports.smallwebrtc.request_handler import SmallWebRTCRequest, SmallWebRTCRequestHandler
from pipecat.transports.whatsapp.api import WhatsAppConnectCall, WhatsAppWebhookRequest
from pipecat.transports.whatsapp.client import WhatsAppClient

import bot
import chat

load_dotenv(override=True)

TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")
VERIFY_TOKEN = os.getenv("WHATSAPP_WEBHOOK_VERIFICATION_TOKEN", "")
GRAPH_URL = f"https://graph.facebook.com/{os.getenv('WHATSAPP_API_VERSION', 'v25.0')}"

NON_TEXT_REPLY = (
    "Please type your question, or tap the call button in this chat to talk to Sahaya.\n"
    "කරුණාකර ඔබේ ප්‍රශ්නය ටයිප් කරන්න, නැතහොත් කතා කිරීමට call බොත්තම ඔබන්න.\n"
    "உங்கள் கேள்வியை தட்டச்சு செய்யவும், அல்லது பேச call பொத்தானை அழுத்தவும்."
)

state: dict = {}
_seen_message_ids: deque = deque(maxlen=500)
_tasks: set[asyncio.Task] = set()


def _spawn(coro):
    """Run work after replying 200 to Meta, keeping a reference so the task isn't garbage-collected."""
    task = asyncio.create_task(coro)
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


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
        # Signature is checked once in whatsapp_webhook(), so the client doesn't need the secret.
        state["calls"] = WhatsAppClient(whatsapp_token=TOKEN, phone_number_id=PHONE_NUMBER_ID, session=session)
        logger.info("Sahaya WhatsApp server ready")
        try:
            yield
        finally:
            await state["calls"].terminate_all_calls()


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
            if field == "calls":
                one = {"object": body["object"], "entry": [{**entry, "changes": [change]}]}
                _spawn(_handle_calls(one))
            elif field == "messages":
                for msg in value.get("messages", []):
                    _spawn(_handle_message(msg))
                for status in value.get("statuses", []):
                    _log_status(status)
    # Answer Meta quickly; the work continues in the background tasks above.
    return {"status": "ok"}


async def _handle_calls(payload: dict):
    try:
        request = WhatsAppWebhookRequest.model_validate(payload)
    except Exception as e:
        logger.warning(f"Call event not understood: {e}")
        return

    async def on_connected(connection, call: WhatsAppConnectCall):
        logger.info(f"WhatsApp call connected (call {call.id})")
        runner_args = SmallWebRTCRunnerArguments(
            webrtc_connection=connection, session_id=str(uuid.uuid4()), body=call
        )
        runner_args.handle_sigint = False
        await bot.bot(runner_args)  # same pipeline as the web call

    try:
        await state["calls"].handle_webhook_request(request, on_connected)
    except Exception as e:
        logger.error(f"WhatsApp call handling failed: {e}")


async def _handle_message(msg: dict):
    msg_id, sender, kind = msg.get("id"), msg.get("from"), msg.get("type")
    if not sender or msg_id in _seen_message_ids:
        return  # Meta sometimes retries the same webhook
    _seen_message_ids.append(msg_id)

    if not sender.startswith(SIM_PREFIX):
        await _graph_post({"messaging_product": "whatsapp", "status": "read", "message_id": msg_id})

    if kind == "text":
        text = msg.get("text", {}).get("body", "")
        logger.info(f"Message from …{sender[-4:]}: {len(text)} chars")
        answer = await chat.reply(sender, text)
    else:
        logger.info(f"Non-text message ({kind}) from …{sender[-4:]}")
        answer = NON_TEXT_REPLY

    await _send({
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": sender,
        "type": "text",
        "text": {"preview_url": False, "body": answer[:4096]},
    })


async def _send(payload: dict):
    """Deliver a reply: simulator users get it on the preview page, real users through WhatsApp."""
    to = payload["to"]
    if to.startswith(SIM_PREFIX):
        _sim_outbox[to].append(payload["text"]["body"])
    else:
        await _graph_post(payload)


def _log_status(status: dict):
    if status.get("status") == "failed":
        for err in status.get("errors", []):
            logger.error(f"WhatsApp delivery failed: {err.get('code')} {err.get('title')}")


async def _graph_post(payload: dict) -> bool:
    url = f"{GRAPH_URL}/{PHONE_NUMBER_ID}/messages"
    try:
        async with state["session"].post(
            url, json=payload, headers={"Authorization": f"Bearer {TOKEN}"}
        ) as resp:
            if resp.status >= 400:
                detail = await resp.text()
                logger.error(f"WhatsApp API error {resp.status}: {detail[:300]}")
                return False
            return True
    except Exception as e:
        logger.error(f"WhatsApp API request failed: {e}")
        return False


# ---------- channel preview (simulator) ----------
# Runs the same message handling and voice pipeline as real WhatsApp, without Meta.
SIM_PREFIX = "sim-"
STATIC_DIR = Path(__file__).parent / "static"
SIMULATOR_PAGE = STATIC_DIR / "simulator.html"
_sim_outbox: dict[str, list[str]] = defaultdict(list)
_webrtc = SmallWebRTCRequestHandler()
app.mount("/simulator/static", StaticFiles(directory=STATIC_DIR), name="simulator-static")


@app.get("/simulator")
async def simulator_page():
    return FileResponse(SIMULATOR_PAGE)


@app.post("/simulator/message")
async def simulator_message(request: Request):
    data = await request.json()
    sender = SIM_PREFIX + str(data.get("session", "demo"))[:40]
    kind = data.get("type", "text")
    msg = {"from": sender, "id": f"sim-{uuid.uuid4()}", "type": kind}
    if kind == "text":
        msg["text"] = {"body": str(data.get("text", ""))[:2000]}
    else:
        msg[kind] = {"id": "simulated"}
    await _handle_message(msg)  # same path as a real WhatsApp message
    return {"replies": _sim_outbox.pop(sender, [])}


@app.post("/simulator/call")
async def simulator_call(request: Request):
    data = await request.json()

    async def on_connection(connection):
        logger.info("Simulator call connected")
        runner_args = SmallWebRTCRunnerArguments(webrtc_connection=connection, session_id=str(uuid.uuid4()))
        runner_args.handle_sigint = False
        _spawn(bot.bot(runner_args))  # same voice pipeline as a real WhatsApp call

    # Browsers hide their address behind ".local" (mDNS) names; looking them up can stall the answer for ~30 s.
    # The simulator runs on the same machine, so drop those candidates and let the connection find its way directly.
    sdp = "\r\n".join(
        line for line in data["sdp"].splitlines() if not (line.startswith("a=candidate") and ".local" in line)
    ) + "\r\n"
    answer = await _webrtc.handle_web_request(SmallWebRTCRequest(sdp=sdp, type=data["type"]), on_connection)
    return answer


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("WHATSAPP_PORT", "7861")))
