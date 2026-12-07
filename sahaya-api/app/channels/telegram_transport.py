"""Pipecat transport for Telegram call audio."""

import asyncio
import time

from loguru import logger as base_logger
from pipecat.audio.utils import create_stream_resampler
from pipecat.frames.frames import InputAudioRawFrame, InterruptionFrame, OutputAudioRawFrame, StartFrame
from pipecat.processors.frame_processor import FrameDirection
from pipecat.transports.base_input import BaseInputTransport
from pipecat.transports.base_output import BaseOutputTransport
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pytgcalls import PyTgCalls
from pytgcalls.types import Device

logger = base_logger.bind(service="telegram")

CALL_RATE = 24000          # audio rate on the Telegram side (mono PCM16)
FRAME_MS = 10              # Telegram external audio is sent in 10 ms frames
FRAME_BYTES = CALL_RATE * FRAME_MS // 1000 * 2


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
        await self._transport.pipeline_ready()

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
        self.audio_logged = False
        self._ready = False
        self._answered = False
        self._ended = False
        self._connected = False
        self._register_event_handler("on_client_connected")
        self._register_event_handler("on_client_disconnected")

    def input(self):
        return self._input

    def output(self):
        return self._output

    async def call_connected(self):
        self._answered = True
        await self._connect_if_ready()

    async def pipeline_ready(self):
        self._ready = True
        if self._ended:
            await self._call_event_handler("on_client_disconnected", self.chat_id)
            return
        await self._connect_if_ready()

    async def _connect_if_ready(self):
        if self._ready and self._answered and not self._ended and not self._connected:
            self._connected = True
            await self._call_event_handler("on_client_connected", self.chat_id)

    async def call_ended(self):
        if self._ended:
            return
        self._ended = True
        self._connected = False
        if self._ready:
            await self._call_event_handler("on_client_disconnected", self.chat_id)

    async def feed(self, pcm: bytes):
        await self._input.feed(pcm)

    async def send_audio(self, pcm: bytes) -> bool:
        if not self._connected:
            return False
        try:
            await self._calls.send_frame(self.chat_id, Device.MICROPHONE, pcm)
            return True
        except Exception as e:
            logger.debug("Telegram audio send ended ({})", type(e).__name__)
            return False
