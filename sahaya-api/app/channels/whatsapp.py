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

from app.channels.vision import VisionReply, respond_to_attachment, respond_to_form
from app.channels.whatsapp_media import IMAGE_TYPES, WhatsAppMedia
from app.services import chat
from app.services.voice import pipeline
from app.services.vision.errors import VisionError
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
        self._media = WhatsAppMedia(settings, session)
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
                await pipeline.run_webrtc(runner)

        await self._calls.handle_webhook_request(request, on_connected)

    async def _handle_message(self, message: dict):
        msg_id, sender = message.get("id"), message.get("from")
        if not msg_id or not sender or msg_id in self._seen_message_ids:
            return
        self._seen_message_ids.append(msg_id)
        await self._graph_post({"messaging_product": "whatsapp", "status": "read", "message_id": msg_id})

        with logger.contextualize(service="whatsapp"):
            try:
                answer = await self._answer_message(message, sender)
                if answer.pdf is not None and answer.filename:
                    await self._send_pdf(sender, answer.pdf, answer.filename, answer.text)
                    return
                await self._send_text(sender, answer.text)
            except VisionError as error:
                if error.status >= 500:
                    log.warning("WhatsApp document request failed (status {})", error.status)
                await self._send_text(sender, str(error))

    async def _answer_message(self, message: dict, sender: str) -> VisionReply:
        kind = message.get("type")
        if kind == "text":
            text = message.get("text", {}).get("body", "")
            log.info("WhatsApp text message received ({} characters)", len(text))
            result = await respond_to_form(text)
            return result if result is not None else VisionReply(await chat.reply(f"whatsapp:{sender}", text))
        if kind in ("image", "document"):
            media = message.get(kind) or {}
            if kind == "document" and media.get("mime_type") not in IMAGE_TYPES:
                return VisionReply("Please send the page as a JPEG, PNG, or WebP image.")
            log.info("WhatsApp document image received")
            return await respond_to_attachment(
                media.get("caption") or "", lambda: self._media.download_image(media.get("id"))
            )
        log.info("WhatsApp media message received")
        return VisionReply(NON_TEXT_REPLY)

    async def _send_text(self, sender: str, text: str):
        await self._send(sender, "text", {"preview_url": False, "body": text[:4096]})

    async def _send_pdf(self, sender: str, pdf: bytes, filename: str, caption: str):
        media_id = await self._media.upload_pdf(pdf, filename)
        sent = await self._send(sender, "document", {
            "id": media_id,
            "filename": filename,
            "caption": caption[:1024],
        })
        if not sent:
            raise VisionError("WhatsApp couldn't deliver the PDF. Please try again or use Sahaya on the web.", 502)

    async def _send(self, sender: str, kind: str, content: dict) -> bool:
        return await self._graph_post({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": sender,
            "type": kind,
            kind: content,
        })

    async def _graph_post(self, payload: dict) -> bool:
        settings = self.settings
        url = f"https://graph.facebook.com/{settings.api_version}/{settings.phone_number_id}/messages"
        try:
            async with self._session.post(
                url, json=payload, headers={"Authorization": f"Bearer {settings.token}"}, allow_redirects=False,
            ) as response:
                if 200 <= response.status < 300:
                    return True
                log.error("WhatsApp API request failed (HTTP {})", response.status)
        except (aiohttp.ClientError, TimeoutError) as error:
            log.error("WhatsApp API request failed ({})", type(error).__name__)
        return False
