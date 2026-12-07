import hashlib
import hmac
from collections import deque
from contextlib import asynccontextmanager
from uuid import uuid4

import aiohttp
from loguru import logger
from pipecat.runner.types import SmallWebRTCRunnerArguments
from pipecat.transports.whatsapp.api import WhatsAppConnectCall, WhatsAppWebhookRequest
from pipecat.transports.whatsapp.client import WhatsAppClient

from app.services import chat, voice
from app.settings import WhatsAppSettings
from app.tasks import BackgroundTasks

log = logger.bind(service="whatsapp")

NON_TEXT_REPLY = (
    "Please type your question, or tap the call button in this chat to talk to Sahaya.\n"
    "කරුණාකර ඔබේ ප්‍රශ්නය ටයිප් කරන්න, නැතහොත් කතා කිරීමට call බොත්තම ඔබන්න.\n"
    "உங்கள் கேள்வியை தட்டச்சு செய்யவும், அல்லது பேச call பொத்தானை அழுத்தவும்."
)


class WhatsApp:
    """Translate Meta webhook events and replies into shared chat and voice calls."""

    def __init__(self, settings: WhatsAppSettings, session: aiohttp.ClientSession):
        self.settings = settings
        self._session = session
        self._calls = WhatsAppClient(
            whatsapp_token=settings.token,
            phone_number_id=settings.phone_number_id,
            session=session,
        )
        self._seen_message_ids: deque[str] = deque(maxlen=500)
        self._tasks = BackgroundTasks()

    @classmethod
    @asynccontextmanager
    async def open(cls, settings: WhatsAppSettings):
        if not settings.configured:
            log.info("WhatsApp is disabled; webhook credentials are incomplete")
            yield None
            return
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
            adapter = cls(settings, session)
            log.info("WhatsApp webhook is enabled")
            try:
                yield adapter
            finally:
                await adapter.close()

    async def close(self):
        try:
            await self._calls.terminate_all_calls()
        finally:
            await self._tasks.close()

    def verify_token(self, token: str) -> bool:
        return hmac.compare_digest(self.settings.verify_token.encode(), token.encode())

    def signature_ok(self, raw_body: bytes, signature: str) -> bool:
        expected = hmac.new(self.settings.app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(f"sha256={expected}".encode(), signature.encode())

    def dispatch(self, body: dict) -> str:
        if body.get("object") != "whatsapp_business_account":
            return "ignored"
        for entry in body.get("entry", []):
            for change in entry.get("changes", []):
                field, value = change.get("field"), change.get("value", {})
                if field == "calls":
                    payload = {"object": body["object"], "entry": [{**entry, "changes": [change]}]}
                    self._tasks.start(self._handle_calls(payload), service="whatsapp", name="WhatsApp call")
                elif field == "messages":
                    for message in value.get("messages", []):
                        self._tasks.start(
                            self._handle_message(message), service="whatsapp", name="WhatsApp message"
                        )
                    for status in value.get("statuses", []):
                        if status.get("status") == "failed":
                            log.warning("WhatsApp reported a failed delivery")
        return "ok"

    async def _handle_calls(self, payload: dict):
        request = WhatsAppWebhookRequest.model_validate(payload)

        async def on_connected(connection, call: WhatsAppConnectCall):
            log.info("WhatsApp voice call connected")
            runner = SmallWebRTCRunnerArguments(
                webrtc_connection=connection, session_id=str(uuid4()), body=call
            )
            runner.handle_sigint = False
            with logger.contextualize(service="whatsapp"):
                await voice.bot(runner)

        await self._calls.handle_webhook_request(request, on_connected)

    async def _handle_message(self, message: dict):
        msg_id, sender = message.get("id"), message.get("from")
        if not msg_id or not sender or msg_id in self._seen_message_ids:
            return
        self._seen_message_ids.append(msg_id)
        await self._graph_post({"messaging_product": "whatsapp", "status": "read", "message_id": msg_id})

        if message.get("type") == "text":
            text = message.get("text", {}).get("body", "")
            log.info("WhatsApp text message received ({} characters)", len(text))
            with logger.contextualize(service="whatsapp"):
                answer = await chat.reply(f"whatsapp:{sender}", text)
        else:
            log.info("WhatsApp media message received")
            answer = NON_TEXT_REPLY

        await self._graph_post({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": sender,
            "type": "text",
            "text": {"preview_url": False, "body": answer[:4096]},
        })

    async def _graph_post(self, payload: dict):
        settings = self.settings
        url = f"https://graph.facebook.com/{settings.api_version}/{settings.phone_number_id}/messages"
        try:
            async with self._session.post(
                url, json=payload, headers={"Authorization": f"Bearer {settings.token}"}
            ) as response:
                if response.status >= 400:
                    log.error("WhatsApp API request failed (HTTP {})", response.status)
        except (aiohttp.ClientError, TimeoutError) as error:
            log.error("WhatsApp API request failed ({})", type(error).__name__)
