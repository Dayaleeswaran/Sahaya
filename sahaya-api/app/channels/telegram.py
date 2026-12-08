"""Connect Telegram messages and audio to the shared Sahaya services."""

import asyncio
import io
import os
import re
import time
from types import SimpleNamespace

from loguru import logger as base_logger
from pytgcalls import PyTgCalls, filters
from pytgcalls.types import CallConfig, ChatUpdate, Direction, ExternalMedia, MediaStream, RecordStream, StreamFrames
from pytgcalls.types.raw import AudioParameters
from pytgcalls.exceptions import CallBusy, CallDeclined, CallDiscarded, TimedOutAnswer
from telethon import TelegramClient, events
from telethon.errors import UserPrivacyRestrictedError
from telethon.tl.types import DocumentAttributeAudio

from app.channels.telegram_transport import CALL_RATE, TelegramCallTransport
from app.channels.vision import VisionReply, respond_to_attachment, respond_to_form
from app.services import chat, forms, office
from app.services.voice import pipeline, replies
from app.services.vision.errors import VisionError
from app.services.vision.workflow import MAX_IMAGE_BYTES
from app.settings import TelegramSessionError, telegram_session
from app.tasks import BackgroundTasks

logger = base_logger.bind(service="telegram")

CALLBACK_RING_SECS = 30
CALLBACK_COOLDOWN_SECS = 600
MISSED_MESSAGE_MAX_AGE = 3600
MESSAGE_ERROR_REPLY = "Sorry, something went wrong. Please try again in a minute, or call me 📞."
VOICE_FAILED_REPLY = "Sorry, I couldn't record the voice message just now. Please try again, or call me 📞."
CALLBACK_PRIVACY_HELP = (
    "I can't call you because your Telegram privacy settings block calls from me.\n"
    "To allow it: Settings → Privacy and Security → Calls → \"Who can call me?\" → Everybody "
    "(or add Sahaya to your contacts). Then ask me to call you again.\n"
    "Or just tap 📞 to call me now."
)


def _has_script(text: str, lang: str) -> bool:
    """True if the text is written mostly in Sinhala ("si") or Tamil ("ta") script."""
    lo, hi = (0x0D80, 0x0DFF) if lang == "si" else (0x0B80, 0x0BFF)
    native = sum(lo <= ord(c) <= hi for c in text)
    latin = sum(c.isascii() and c.isalpha() for c in text)
    return native > latin


def _telegram_format(text: str) -> str:
    """WhatsApp-style answer -> Telegram Markdown: *bold* -> **bold**, long form/source URLs -> short [name](url) links."""
    return re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"**\1**", chat.linked(text))


class Telegram:
    def __init__(self):
        session = telegram_session()
        self.max_calls = max(1, int(os.getenv("TG_MAX_CALLS", "3")))
        self.client = TelegramClient(session, int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"],
                                     catch_up=True)
        self.calls = PyTgCalls(self.client)
        self.active: dict[int, TelegramCallTransport] = {}
        self.tasks = BackgroundTasks()
        self._last_callback: dict[int, float] = {}
        self._pending_callbacks: set[int] = set()
        self._last_answer: dict[str, str] = {}  # user -> Sahaya's last text answer (for "send it as a voice message")
        self._closing = False

    async def start(self):
        self.calls.on_update(filters.chat_update(ChatUpdate.Status.INCOMING_CALL))(self.on_incoming_call)
        self.calls.on_update(filters.stream_frame(Direction.INCOMING))(self.on_frames)
        self.calls.on_update(filters.chat_update(ChatUpdate.Status.LEFT_CALL))(self.on_call_ended)
        self.client.add_event_handler(self.on_message, events.NewMessage(incoming=True, func=lambda e: e.is_private))

        # An expired session must never trigger a terminal login prompt inside the server.
        await self.client.connect()
        if not await self.client.is_user_authorized():
            raise TelegramSessionError("Telegram session expired. Run the one-time login to refresh it.")
        await self.calls.start()
        logger.info("Telegram is online")

    async def close(self):
        self._closing = True
        self.client.remove_event_handler(self.on_message)
        await self.tasks.close()
        for chat_id in tuple(self.active):
            try:
                await self.calls.leave_call(chat_id)
            except Exception as error:
                logger.debug("Telegram call shutdown failed ({})", type(error).__name__)
        self.active.clear()
        await self.client.disconnect()

    async def _connect(self, chat_id: int, outgoing: bool = False) -> Exception | None:
        """Answer an incoming call, or place a call-back, and run the Sahaya voice pipeline on it.
        Returns None when connected, or the error that stopped the call."""
        transport = TelegramCallTransport(self.calls, chat_id)
        self.active[chat_id] = transport
        params = AudioParameters(CALL_RATE, 1)
        config = CallConfig(timeout=CALLBACK_RING_SECS) if outgoing else None
        # Start Gemini while Telegram connects. The transport waits for both sides before greeting.
        pipeline = self.tasks.start(self._run_call(transport), service="telegram", name="Telegram voice call")
        try:
            # Incoming: answers the call. Outgoing: rings the user and waits until they pick up (or the timeout).
            await self.calls.play(chat_id, MediaStream(ExternalMedia.AUDIO, params), config=config)  # our audio = Sahaya's voice
            await self.calls.record(chat_id, RecordStream(audio=True, audio_parameters=params))     # receive the caller's audio
        except Exception as e:
            logger.error("Could not {} the Telegram call ({})", "place" if outgoing else "answer", type(e).__name__)
            if pipeline is not None:
                self.tasks.start(self._stop_pipeline(transport, pipeline), service="telegram",
                                 name="Telegram failed call cleanup")
            return e
        await transport.call_connected()
        return None

    async def _stop_pipeline(self, transport: TelegramCallTransport, pipeline: asyncio.Task):
        await transport.call_ended()
        try:
            await asyncio.wait_for(asyncio.shield(pipeline), timeout=10)
        except TimeoutError:
            pipeline.cancel()
            await asyncio.gather(pipeline, return_exceptions=True)

    def _lines_full(self) -> bool:
        return len(self.active) + len(self._pending_callbacks) >= self.max_calls

    async def on_incoming_call(self, _, update: ChatUpdate):
        chat_id = update.chat_id
        if self._closing or chat_id in self.active:
            return
        self._pending_callbacks.discard(chat_id)
        if self._lines_full():
            logger.info("Incoming Telegram call declined because all {} lines are busy", self.max_calls)
            try:
                await self.calls.leave_call(chat_id)
            except Exception as e:
                logger.debug("Telegram decline failed ({})", type(e).__name__)
            return
        logger.info("Answering an incoming Telegram call")
        await self._connect(chat_id)


    # ---------- "call me back" ----------
    def _callback_tool(self, user_id: int):
        """A chat tool, only offered on Telegram, that lets the chat agent call this user back."""
        async def call_me_back() -> dict:
            """Call the user on Telegram right now so they can talk to Sahaya by voice. Use this ONLY when the user asks
            Sahaya to call them (e.g. "call me", "can you call me?", "මට call කරන්න", "என்னை அழையுங்கள்")."""
            if user_id in self.active or user_id in self._pending_callbacks:
                return {"status": "already_on_call", "message": "The user already has a call with Sahaya."}
            if self._closing or self._lines_full():
                return {"status": "busy", "message": "All of Sahaya's call lines are busy. Ask the user to try again."}
            last = self._last_callback.get(user_id, 0.0)
            if time.monotonic() - last < CALLBACK_COOLDOWN_SECS:
                return {"status": "too_soon",
                        "message": "Sahaya called this user a few minutes ago. Ask them to call Sahaya instead (📞 button)."}
            self._last_callback[user_id] = time.monotonic()
            self._pending_callbacks.add(user_id)
            self.tasks.start(self._place_callback(user_id), service="telegram", name="Telegram callback")
            return {"status": "calling", "message": "Tell the user you are calling them now and to answer the call."}
        return call_me_back


    # ---------- official forms (PDF + official link) ----------
    def _file_sender(self, chat_id: int):
        async def send_file(data: bytes, name: str, caption: str):
            file = io.BytesIO(data)
            file.name = name
            await self.client.send_file(chat_id, file, caption=caption, force_document=True)
        return send_file


    def _form_tool(self, chat_id: int, user_key: str):
        """A chat tool, only offered on Telegram, that sends official application forms as PDF files."""
        async def send_form(record_id: str = "", which: str = "") -> dict:
            """Send the official application form(s) for a service to the user's chat as a PDF file with the official
            link. You CAN send files to this chat. Use this when the user asks for the form / a copy of the form / the
            application, or asks you to send it to their chat (e.g. "send me the form", "form eka evanna",
            "படிவத்தை அனுப்புங்கள்").

            Args:
                record_id: The record_id from search_gov_kb. Leave empty for the service last discussed.
                which: Which form, if the user named one (e.g. "translation"); empty for all of the service's forms.
            """
            async def send_text(text: str):
                await self.client.send_message(chat_id, text, link_preview=False)
            rid = forms.resolve(record_id, chat.last_service(user_key))
            return await forms.send_forms(rid, which, self._file_sender(chat_id), send_text)
        return send_form


    async def _place_callback(self, user_id: int):
        try:
            await asyncio.sleep(2)  # let the "calling you now" message arrive first
        except asyncio.CancelledError:
            self._pending_callbacks.discard(user_id)
            raise
        if user_id not in self._pending_callbacks:
            return
        self._pending_callbacks.remove(user_id)
        if self._closing:
            return
        logger.info("Starting a Telegram callback")
        error = await self._connect(user_id, outgoing=True)
        if error is None:
            return
        if not isinstance(error, (TimedOutAnswer, CallDeclined, CallBusy, CallDiscarded)):
            self._last_callback.pop(user_id, None)  # it never rang: don't make the user wait 10 minutes to try again
        if isinstance(error, UserPrivacyRestrictedError):
            await self.client.send_message(user_id, CALLBACK_PRIVACY_HELP)
        else:
            await self.client.send_message(user_id, "I couldn't reach you. You can call me anytime with the 📞 button.")


    async def _run_call(self, transport: TelegramCallTransport):
        async def send_chat(text: str):
            """'Send the details to my chat': message the caller in the same Telegram chat."""
            await self.client.send_message(transport.chat_id, _telegram_format(text), link_preview=False)

        try:
            await pipeline.run_bot(
                transport,
                SimpleNamespace(handle_sigint=False, body={"telegram_chat_id": transport.chat_id, "send_chat": send_chat,
                                                           "send_file": self._file_sender(transport.chat_id)}),
            )
        except Exception as e:
            logger.error("Telegram voice pipeline ended with an error ({})", type(e).__name__)
        finally:
            if self.active.get(transport.chat_id) is transport:
                try:
                    await self.calls.leave_call(transport.chat_id)
                except Exception:
                    pass
                finally:
                    if self.active.get(transport.chat_id) is transport:
                        self.active.pop(transport.chat_id)
            logger.info("Telegram call finished")


    async def on_frames(self, _, update: StreamFrames):
        transport = self.active.get(update.chat_id)
        if not transport:
            return
        if not transport.audio_logged and update.frames:
            transport.audio_logged = True
            logger.info(f"Receiving caller audio (device={update.device}, {len(update.frames[0].frame)} bytes/frame)")
        for f in update.frames:
            await transport.feed(f.frame)


    async def on_call_ended(self, _, update: ChatUpdate):
        transport = self.active.get(update.chat_id)
        if transport:
            logger.info("Caller hung up")
            await transport.call_ended()


    # Text messages to the Sahaya account -> same chat agent as WhatsApp.
    # ---------- voice messages ----------
    async def _send_voice_note(self, chat_id: int, text: str) -> bool:
        """Speak the text (Gemini text-to-speech) and send it as a Telegram voice note. False if it couldn't be made."""
        async with self.client.action(chat_id, "record-audio"):
            note = await replies.speak(text)
        if not note:
            return False
        ogg, seconds = note
        file = io.BytesIO(ogg)
        file.name = "sahaya-reply.ogg"
        await self.client.send_file(chat_id, file, voice_note=True,
                                    attributes=[DocumentAttributeAudio(duration=seconds, voice=True)])
        return True

    async def _voice_in_background(self, chat_id: int, text: str, lang: str):
        """Speak in the user's language: Sinhala for Sinhala/Singlish users, Tamil for Tamil/Tanglish users (a
        romanised text would be read out like English). The translation keeps every number; if it can't be made,
        the text is spoken as it is."""
        if lang in ("si", "ta") and not _has_script(text, lang):
            text = await chat.translate(text, lang) or text
        if not await self._send_voice_note(chat_id, text):
            await self.client.send_message(chat_id, VOICE_FAILED_REPLY)

    def _voice_tool(self, chat_id: int, user_key: str, sent: list, lang: str = "en"):
        """A chat tool, only offered on Telegram, that sends a voice message (voice note) to the user's chat."""
        async def send_voice_message(text: str = "") -> dict:
            """Send a voice message (a voice note the user can play) to the user's chat. You CAN send voice messages
            in this chat. Use this when the user asks for a voice message, an audio, to hear it, or to have something
            read out (e.g. "send me a voice message", "voice eka evanna", "voice note la sollu",
            "குரல் செய்தி அனுப்புங்கள்"), and when they ask for more after a voice message.

            Args:
                text: What to say, as short, natural spoken sentences in the user's language (Sinhala script for
                    Sinhala or Singlish users, Tamil script for Tamil or Tanglish users): no links, no emoji, no
                    lists or headings. Use only facts already given in this conversation or found with search_gov_kb
                    (copy every fee and number exactly). For a long answer give the main points in under one minute
                    (about 120 words); for "more details", say what the earlier voice message left out.
                    Leave empty to read out your last answer.
            """
            say = text.strip() or self._last_answer.get(user_key, "")
            if not replies.spoken_text(say):
                return {"status": "nothing_to_send", "message": "There is nothing to read out yet. Ask what they need."}
            sent.append(say)
            self.tasks.start(self._voice_in_background(chat_id, say, lang), service="telegram",
                             name="Telegram voice message")
            return {"status": "sending",
                    "message": "The voice message is being recorded and will arrive in a few seconds. Tell the user "
                               "this in one short sentence. Don't repeat its content in the text reply."}
        return send_voice_message


    async def _answer(self, event, text: str, prefix: str = "", voice: bool = False):
        """Run the chat agent (with Telegram's call-back, form and voice tools) and reply; when the user sent a voice
        note, the answer is also sent as a voice note (unless the agent already sent one)."""
        voice_sent: list = []
        async with self.client.action(event.chat_id, "typing"):
            user_key = f"telegram:{event.sender_id}"
            answer = await chat.reply(user_key, text, extra_tools=[self._callback_tool(event.sender_id),
                                                                   self._form_tool(event.chat_id, user_key),
                                                                   self._voice_tool(event.chat_id, user_key, voice_sent,
                                                                                    chat.spoken_language(text))])
        await event.reply(prefix + _telegram_format(answer), link_preview=False)
        if voice_sent:  # so "more details" next knows what the voice message said, and that the user is listening
            chat.note_voice_message(user_key, " ".join(voice_sent))
        else:
            self._last_answer[user_key] = answer  # what "read that out" / "send it as a voice message" refers to
        if voice and not voice_sent:
            await self._send_voice_note(event.chat_id, answer)


    async def on_message(self, event):
        age = time.time() - event.message.date.timestamp()
        if age > MISSED_MESSAGE_MAX_AGE:
            logger.info("Skipping a Telegram message outside the one-hour catch-up window")
            return
        logger.info("Telegram message received")
        try:
            with base_logger.contextualize(service="telegram"):
                await self._handle_message(event)
        except Exception as error:
            logger.error("Telegram message handling failed ({})", type(error).__name__)
            try:
                await event.reply(MESSAGE_ERROR_REPLY)
            except Exception as send_error:
                logger.warning("Could not send the Telegram error reply ({})", type(send_error).__name__)

    async def _handle_message(self, event):
        msg = event.message
        file = msg.file
        mime = file.mime_type if file else None
        if msg.photo or (msg.document and mime in {"image/jpeg", "image/png", "image/webp"}):
            async def download():
                if file and file.size and file.size > MAX_IMAGE_BYTES:
                    raise VisionError("Each image must be 5 MB or less.", 413)
                data = bytearray()
                async for chunk in self.client.iter_download(msg.media, request_size=64 * 1024):
                    if len(data) + len(chunk) > MAX_IMAGE_BYTES:
                        raise VisionError("Each image must be 5 MB or less.", 413)
                    data.extend(chunk)
                return bytes(data)

            try:
                result = await respond_to_attachment(event.raw_text or "", download)
            except VisionError as error:
                result = VisionReply(str(error))
            await self._send_vision(event, result)
            return
        if msg.voice or msg.audio:  # 🎤 voice note: understand it, answer in text and as a voice note
            async with self.client.action(event.chat_id, "typing"):
                audio = await msg.download_media(file=bytes)
                heard = await chat.transcribe(audio, (msg.file.mime_type if msg.file else None) or "audio/ogg")
            if not heard:
                await event.reply("Sorry, I couldn't hear that clearly. Please try again, or type your question.")
                return
            logger.info("Telegram voice note transcribed ({} characters)", len(heard))
            await self._answer(event, heard, prefix=f"🎤 __{heard}__\n\n", voice=True)
            return
        if msg.geo:  # 📍 shared location: find the office for that spot (coordinates are not stored or logged)
            async with self.client.action(event.chat_id, "typing"):
                where = await office.place_from_location(msg.geo.lat, msg.geo.long)
            if not where:
                await event.reply("I couldn't tell which village or town that is. Please type the name of your village or town.")
                return
            logger.info("Location received")
            label = where["place"] + (f", {where['district']} district" if where.get("district") else "")
            await self._answer(event, f"I live in {label}. Which Divisional Secretariat office should I go to?",
                          prefix=f"📍 {label}\n\n")
            return
        if not event.raw_text:
            await event.reply("Type a question, send a voice note, share your location, or call. "
                              "Send /vision for help with document photos.")
            return
        try:
            result = await respond_to_form(event.raw_text)
        except VisionError as error:
            result = VisionReply(str(error))
        if result is not None:
            await self._send_vision(event, result)
            return
        await self._answer(event, event.raw_text)

    async def _send_vision(self, event, result: VisionReply):
        if result.pdf is not None and result.filename:
            await self._file_sender(event.chat_id)(result.pdf, result.filename, result.text)
        else:
            await event.reply(result.text[:4000], parse_mode=None, link_preview=False)
