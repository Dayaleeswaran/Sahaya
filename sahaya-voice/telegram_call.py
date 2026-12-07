"""Sahaya answers real Telegram calls (and messages) on its own Telegram account.

A citizen calls the "Sahaya" contact on Telegram like any person. This service answers the call and connects the audio
to the same voice pipeline as the web/WhatsApp call (bot.run_bot): Gemini Live, quiet mode, office search, etc.
Text messages to the account are answered by the same chat agent as WhatsApp (chat.reply).

Setup once:  fill TG_API_ID / TG_API_HASH / TG_PHONE in .env, then run  .venv\\Scripts\\python telegram_login.py
Run:         .venv\\Scripts\\python telegram_call.py
"""

import asyncio
import io
import re
import sys
import time
from types import SimpleNamespace

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import os

from dotenv import load_dotenv
from loguru import logger
from pipecat.audio.utils import create_stream_resampler
from pipecat.frames.frames import InputAudioRawFrame, InterruptionFrame, OutputAudioRawFrame, StartFrame
from pipecat.processors.frame_processor import FrameDirection
from pipecat.transports.base_input import BaseInputTransport
from pipecat.transports.base_output import BaseOutputTransport
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pytgcalls import PyTgCalls, filters
from pytgcalls.types import CallConfig, ChatUpdate, Device, Direction, ExternalMedia, MediaStream, RecordStream, StreamFrames
from pytgcalls.types.raw import AudioParameters
from pytgcalls.exceptions import CallBusy, CallDeclined, CallDiscarded, TimedOutAnswer
from telethon import TelegramClient, events
from telethon.errors import UserPrivacyRestrictedError
from telethon.tl.types import DocumentAttributeAudio

import bot
import chat
import forms
import office
import voice_reply

load_dotenv(override=True)

CALL_RATE = 24000          # audio rate on the Telegram side (mono PCM16)
FRAME_MS = 10              # Telegram external audio is sent in 10 ms frames
FRAME_BYTES = CALL_RATE * FRAME_MS // 1000 * 2


# ----------------------------------------------------------------------------------------------------------------------
# A small Pipecat transport: caller audio from Telegram -> pipeline, Sahaya's audio -> Telegram
# ----------------------------------------------------------------------------------------------------------------------
class _TelegramInput(BaseInputTransport):
    def __init__(self, transport: "TelegramCallTransport", params: TransportParams, **kwargs):
        super().__init__(params, **kwargs)
        self._transport = transport
        self._resampler = create_stream_resampler()
        self._started = False

    async def start(self, frame: StartFrame):
        await super().start(frame)
        await self.set_transport_ready(frame)
        self._started = True
        # The greeting starts from call_connected(), which _connect() fires once the call is actually answered. The
        # pipeline itself (and its Gemini connection) is started earlier, while the call is still being set up.

    async def feed(self, pcm: bytes):
        """Caller audio (PCM16 mono, CALL_RATE) from the Telegram call."""
        if not self._started or not pcm:
            return
        audio = await self._resampler.resample(pcm, CALL_RATE, self.sample_rate)
        await self.push_audio_frame(InputAudioRawFrame(audio=audio, sample_rate=self.sample_rate, num_channels=1))


class _TelegramOutput(BaseOutputTransport):
    def __init__(self, transport: "TelegramCallTransport", params: TransportParams, **kwargs):
        super().__init__(params, **kwargs)
        self._transport = transport
        self._resampler = create_stream_resampler()
        self._buffer = bytearray()
        self._next_send = 0.0

    async def start(self, frame: StartFrame):
        await super().start(frame)
        await self.set_transport_ready(frame)

    async def process_frame(self, frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, InterruptionFrame):
            self._buffer.clear()  # caller interrupted (or quiet mode): drop what's not sent yet
            self._next_send = 0.0

    async def write_audio_frame(self, frame: OutputAudioRawFrame) -> bool:
        audio = await self._resampler.resample(frame.audio, frame.sample_rate, CALL_RATE)
        self._buffer.extend(audio)
        while len(self._buffer) >= FRAME_BYTES:
            chunk = bytes(self._buffer[:FRAME_BYTES])
            del self._buffer[:FRAME_BYTES]
            if not await self._transport.send_audio(chunk):
                return False
            # Pace like a real speaker so audio isn't sent faster than it plays.
            now = time.monotonic()
            self._next_send = max(self._next_send, now) + FRAME_MS / 1000
            await asyncio.sleep(max(0.0, self._next_send - now - FRAME_MS / 1000))
        return True


class TelegramCallTransport(BaseTransport):
    """One Telegram private call. Fires on_client_connected / on_client_disconnected like the other transports."""

    def __init__(self, calls: PyTgCalls, chat_id: int):
        super().__init__()
        self._calls = calls
        self.chat_id = chat_id
        params = TransportParams(audio_in_enabled=True, audio_out_enabled=True)
        self._input = _TelegramInput(self, params, name="TelegramInput")
        self._output = _TelegramOutput(self, params, name="TelegramOutput")
        self._connected = False
        self.audio_logged = False  # first audio frame of this call logged
        self._register_event_handler("on_client_connected")
        self._register_event_handler("on_client_disconnected")

    def input(self):
        return self._input

    def output(self):
        return self._output

    async def call_connected(self):
        if not self._connected:
            self._connected = True
            await self._call_event_handler("on_client_connected", self.chat_id)

    async def call_ended(self):
        if self._connected:
            self._connected = False
            await self._call_event_handler("on_client_disconnected", self.chat_id)

    async def abort(self):
        """The call never connected (declined, not answered, blocked): stop the pipeline started for it."""
        self._connected = False
        await self._call_event_handler("on_client_disconnected", self.chat_id)

    async def feed(self, pcm: bytes):
        await self._input.feed(pcm)

    async def send_audio(self, pcm: bytes) -> bool:
        try:
            await self._calls.send_frame(self.chat_id, Device.MICROPHONE, pcm)
            return True
        except Exception as e:
            logger.debug(f"send_frame stopped: {e}")
            return False


# ----------------------------------------------------------------------------------------------------------------------
# The service
# ----------------------------------------------------------------------------------------------------------------------
# Created inside main(): py-tgcalls binds to the event loop that exists when it is created, so it must be the running
# loop (creating it at import time gave "Future attached to a different loop" when answering calls).
client: TelegramClient
calls: PyTgCalls
active: dict[int, TelegramCallTransport] = {}   # chat id -> call; each call has its own Gemini Live session
_tasks: set[asyncio.Task] = set()
# Calls at the same time. Each one is a separate Gemini Live session (billed per minute) — raise with care.
MAX_CALLS = max(1, int(os.getenv("TG_MAX_CALLS", "3")))


def _spawn(coro) -> asyncio.Task:
    task = asyncio.create_task(coro)
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return task


async def _connect(chat_id: int, outgoing: bool = False) -> Exception | None:
    """Answer an incoming call, or place a call-back, and run the Sahaya voice pipeline on it.
    Returns None when connected, or the error that stopped the call."""
    transport = TelegramCallTransport(calls, chat_id)
    active[chat_id] = transport
    params = AudioParameters(CALL_RATE, 1)
    config = CallConfig(timeout=CALLBACK_RING_SECS) if outgoing else None
    # Start the voice pipeline first: connecting to Gemini takes ~2.5 s, so do it while the call is being answered
    # (or, for a call-back, while the phone rings) instead of after. The greeting waits for call_connected() below.
    pipeline = _spawn(_run_call(transport))
    try:
        # Incoming: answers the call. Outgoing: rings the user and waits until they pick up (or the timeout).
        await calls.play(chat_id, MediaStream(ExternalMedia.AUDIO, params), config=config)  # our audio = Sahaya's voice
        await calls.record(chat_id, RecordStream(audio=True, audio_parameters=params))     # receive the caller's audio
    except Exception as e:
        logger.error(f"Could not {'place' if outgoing else 'answer'} the call: {type(e).__name__}: {e}")
        _spawn(_stop_pipeline(transport, pipeline))  # its clean-up frees the line and leaves the call
        return e
    await transport.call_connected()  # caller is on the line: Sahaya greets them
    return None


async def _stop_pipeline(transport: TelegramCallTransport, pipeline: asyncio.Task):
    try:
        await transport.abort()
        await asyncio.wait_for(asyncio.shield(pipeline), 10)
    except Exception:
        pipeline.cancel()


def _lines_full() -> bool:
    return len(active) >= MAX_CALLS


async def on_incoming_call(_, update: ChatUpdate):
    chat_id = update.chat_id
    if chat_id in active:  # the same caller is already connected (repeated update)
        return
    if _lines_full():
        logger.info(f"Incoming call from …{str(chat_id)[-4:]}: all {MAX_CALLS} lines busy, declining")
        try:
            await calls.leave_call(chat_id)
        except Exception as e:
            logger.debug(f"decline failed: {e}")
        return
    logger.info(f"Incoming Telegram call from …{str(chat_id)[-4:]}: answering ({len(active) + 1}/{MAX_CALLS} lines)")
    await _connect(chat_id)


# ---------- "call me back" ----------
CALLBACK_RING_SECS = 30          # give up if the user doesn't pick up
CALLBACK_COOLDOWN_SECS = 600     # at most one call-back per user per 10 minutes (keeps the account safe from spam limits)
_last_callback: dict[int, float] = {}   # only calls that actually rang count
CALLBACK_PRIVACY_HELP = (
    "I can't call you because your Telegram privacy settings block calls from me.\n"
    "To allow it: Settings → Privacy and Security → Calls → \"Who can call me?\" → Everybody "
    "(or add Sahaya to your contacts). Then ask me to call you again.\n"
    "Or just tap 📞 to call me now."
)


def _callback_tool(user_id: int):
    """A chat tool, only offered on Telegram, that lets the chat agent call this user back."""
    async def call_me_back() -> dict:
        """Call the user on Telegram right now so they can talk to Sahaya by voice. Use this ONLY when the user asks
        Sahaya to call them (e.g. "call me", "can you call me?", "මට call කරන්න", "என்னை அழையுங்கள்")."""
        if user_id in active:
            return {"status": "already_on_call", "message": "The user is already on a call with Sahaya."}
        if _lines_full():
            return {"status": "busy", "message": "All of Sahaya's call lines are busy. Ask the user to try again in a "
                                                 "few minutes, or to call Sahaya with the 📞 button."}
        last = _last_callback.get(user_id, 0.0)
        if time.monotonic() - last < CALLBACK_COOLDOWN_SECS:
            return {"status": "too_soon",
                    "message": "Sahaya called this user a few minutes ago. Ask them to call Sahaya instead (📞 button)."}
        _last_callback[user_id] = time.monotonic()
        _spawn(_place_callback(user_id))
        return {"status": "calling", "message": "Tell the user you are calling them now and to answer the call."}
    return call_me_back


# ---------- official forms (PDF + official link) ----------
def _file_sender(chat_id: int):
    async def send_file(data: bytes, name: str, caption: str):
        file = io.BytesIO(data)
        file.name = name
        await client.send_file(chat_id, file, caption=caption, force_document=True)
    return send_file


def _form_tool(chat_id: int):
    """A chat tool, only offered on Telegram, that sends official application forms as PDF files."""
    async def send_form(record_id: str, which: str = "") -> dict:
        """Send the official application form(s) for a service to the user as a PDF file with the official link.
        Use this ONLY when the user asks for the form / a copy of the form / the application (e.g. "send me the
        form", "form eka evanna", "படிவத்தை அனுப்புங்கள்").

        Args:
            record_id: The record_id returned by search_gov_kb for that service (call search_gov_kb first).
            which: Which form, if the user named one (e.g. "translation"); empty for all of the service's forms.
        """
        async def send_text(text: str):
            await client.send_message(chat_id, text, link_preview=False)
        return await forms.send_forms(record_id, which, _file_sender(chat_id), send_text)
    return send_form


async def _place_callback(user_id: int):
    await asyncio.sleep(2)  # let the "calling you now" message arrive first
    logger.info(f"Calling back …{str(user_id)[-4:]}")
    error = await _connect(user_id, outgoing=True)
    if error is None:
        return
    if not isinstance(error, (TimedOutAnswer, CallDeclined, CallBusy, CallDiscarded)):
        _last_callback.pop(user_id, None)  # it never rang: don't make the user wait 10 minutes to try again
    if isinstance(error, UserPrivacyRestrictedError):
        await client.send_message(user_id, CALLBACK_PRIVACY_HELP)
    else:
        await client.send_message(user_id, "I couldn't reach you. You can call me anytime with the 📞 button.")


async def _run_call(transport: TelegramCallTransport):
    async def send_chat(text: str):
        """'Send the details to my chat': message the caller in the same Telegram chat."""
        await client.send_message(transport.chat_id, _telegram_format(text), link_preview=False)

    try:
        await bot.run_bot(
            transport,
            SimpleNamespace(handle_sigint=False, body={"telegram_chat_id": transport.chat_id, "send_chat": send_chat,
                                                       "send_file": _file_sender(transport.chat_id)}),
        )
    except Exception as e:
        logger.error(f"Voice pipeline ended with an error: {type(e).__name__}: {e}")
    finally:
        mine = active.get(transport.chat_id) is transport  # False if the same person has a newer call now
        if mine:
            active.pop(transport.chat_id, None)
        if mine or transport.chat_id not in active:
            try:
                await calls.leave_call(transport.chat_id)
            except Exception:
                pass
        logger.info("Telegram call finished")


async def on_frames(_, update: StreamFrames):
    transport = active.get(update.chat_id)
    if not transport:
        return
    if not transport.audio_logged:
        transport.audio_logged = True
        logger.info(f"Receiving audio from …{str(update.chat_id)[-4:]} (device={update.device}, "
                    f"{len(update.frames[0].frame)} bytes/frame)")
    for f in update.frames:
        await transport.feed(f.frame)


async def on_call_ended(_, update: ChatUpdate):
    transport = active.get(update.chat_id)
    if transport:
        logger.info("Caller hung up")
        await transport.call_ended()


# Text messages to the Sahaya account -> same chat agent as WhatsApp.
def _telegram_format(text: str) -> str:
    return re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"**\1**", text)  # WhatsApp *bold* -> Telegram **bold**


async def _answer(event, text: str, prefix: str = "", voice: bool = False):
    """Run the chat agent (with Telegram's call-back tool) and reply; optionally also as a voice note."""
    async with client.action(event.chat_id, "typing"):
        answer = await chat.reply(f"tg-{event.sender_id}", text,
                                  extra_tools=[_callback_tool(event.sender_id), _form_tool(event.chat_id)])
    await event.reply(prefix + _telegram_format(answer), link_preview=False)
    if voice:
        async with client.action(event.chat_id, "record-audio"):
            note = await voice_reply.speak(answer)
        if note:
            ogg, seconds = note
            file = io.BytesIO(ogg)
            file.name = "sahaya-reply.ogg"
            await client.send_file(event.chat_id, file, voice_note=True,
                                   attributes=[DocumentAttributeAudio(duration=seconds, voice=True)])


MISSED_MSG_MAX_AGE = 60 * 60  # on start-up, answer messages that arrived while Sahaya was offline, if this recent
MESSAGE_ERROR_REPLY = ("Sorry, something went wrong on my side. Please send your message again in a minute, "
                       "or call me 📞.")


async def on_message(event):
    age = time.time() - event.message.date.timestamp()
    who = f"…{str(event.sender_id)[-4:]}"
    if age > MISSED_MSG_MAX_AGE:
        logger.info(f"Skipping an old message from {who} ({age / 3600:.1f} h old, sent while Sahaya was offline)")
        return
    logger.info(f"Message from {who}" + (f" (sent {age / 60:.0f} min ago, while Sahaya was offline)" if age > 120 else ""))
    try:
        await _handle_message(event)
    except Exception as e:
        # Never leave the user with silence: say something went wrong, and log why.
        logger.exception(f"Could not answer the message from {who}: {type(e).__name__}: {e}")
        try:
            await event.reply(MESSAGE_ERROR_REPLY)
        except Exception:
            pass


async def _handle_message(event):
    msg = event.message
    if msg.voice or msg.audio:  # 🎤 voice note: understand it, answer in text and as a voice note
        async with client.action(event.chat_id, "typing"):
            audio = await msg.download_media(file=bytes)
            heard = await chat.transcribe(audio, (msg.file.mime_type if msg.file else None) or "audio/ogg")
        if not heard:
            await event.reply("Sorry, I couldn't hear that clearly. Please try again, or type your question.")
            return
        logger.info(f"Voice note from …{str(event.sender_id)[-4:]}: {len(heard)} chars")
        await _answer(event, heard, prefix=f"🎤 __{heard}__\n\n", voice=True)
        return
    if msg.geo:  # 📍 shared location: find the office for that spot (coordinates are not stored or logged)
        async with client.action(event.chat_id, "typing"):
            where = await office.place_from_location(msg.geo.lat, msg.geo.long)
        if not where:
            await event.reply("I couldn't tell which village or town that is. Please type the name of your village or town.")
            return
        logger.info("Location received")
        label = where["place"] + (f", {where['district']} district" if where.get("district") else "")
        await _answer(event, f"I live in {label}. Which Divisional Secretariat office should I go to?",
                      prefix=f"📍 {label}\n\n")
        return
    if not event.raw_text:
        await event.reply("Please type your question, send a voice message 🎤, share your location 📍, or call me 📞.")
        return
    await _answer(event, event.raw_text)


async def main():
    global client, calls
    # catch_up: also receive the messages sent while Sahaya was not running (Telethon drops them by default)
    client = TelegramClient("sahaya", int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"], catch_up=True)
    calls = PyTgCalls(client)
    calls.on_update(filters.chat_update(ChatUpdate.Status.INCOMING_CALL))(on_incoming_call)
    calls.on_update(filters.stream_frame(Direction.INCOMING))(on_frames)
    calls.on_update(filters.chat_update(ChatUpdate.Status.LEFT_CALL))(on_call_ended)
    client.add_event_handler(on_message, events.NewMessage(incoming=True, func=lambda e: e.is_private))

    _spawn(bot.keep_warm())  # Google token ready before anyone calls, so the greeting starts faster
    await calls.start()  # starts Telethon too, using sahaya.session
    me = await client.get_me()
    logger.info(f"Sahaya is online on Telegram as {me.first_name} — waiting for calls and messages")
    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
