"""Quiet mode for the Sahaya voice bot.

When the caller says "shut up", "stop talking", "be quiet" (English, Sinhala, Tamil, Singlish or Tanglish),
Sahaya stops at once and stays silent until the caller says its name ("Sahaya") again.

Two processors share one switch:
  QuietListener  sits BEFORE the LLM and reads the caller's words (Gemini sends them upstream as TranscriptionFrame).
  QuietGate      sits AFTER the LLM and blocks Sahaya's voice and text while quiet.
"""

import re

from loguru import logger
from pipecat.frames.frames import Frame, LLMTextFrame, OutputAudioRawFrame, TranscriptionFrame, TTSTextFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

# Phrases that always mean "be quiet", wherever they appear in what the caller said.
STOP_PHRASES = [
    # English
    r"shut ?up", r"stop talking", r"stop speaking", r"be quiet", r"keep quiet", r"quiet please",
    r"please be quiet", r"don'?t talk", r"do not talk", r"stop it", r"enough talking", r"no more talking",
    r"mute yourself", r"go quiet", r"stay quiet",
    # Sinhala (script) and Singlish
    r"කට වහ", r"කතා කරන්න එපා", r"කතා නොකර", r"නිශ්ශබ්ද", r"ඇති කතා කළා",
    r"කතා\s*(?:\S+\s*)?නවත්", r"කථා\s*(?:\S+\s*)?නවත්",  # "කතා කිරීම නවත්වන්න" = stop talking
    r"kata wah", r"katha karanna epa", r"kathaa karanna epa", r"nawaththanna", r"nawathinna", r"nishshabda",
    # Tamil (script) and Tanglish
    r"வாயை மூடு", r"வாய மூடு", r"பேசாதே", r"பேச வேண்டாம்", r"அமைதியாக இரு", r"அமைதியா இரு",
    r"பேசுவதை நிறுத்து", r"பேச்சை நிறுத்து",
    r"vaaya moodu", r"vaayai moodu", r"pesaadhe", r"pesathe", r"pesa vendam", r"amaidhiya iru", r"niruthu", r"niruththu",
]
# Single words that mean "be quiet" only when they are (almost) the whole sentence, e.g. "Stop." but not "bus stop".
SHORT_STOP_WORDS = {"stop", "quiet", "silence", "enough", "hush", "shh", "shhh", "mute",
                    "නවත්තන්න", "නවත්වන්න", "නවතින්න", "ඇති", "நிறுத்து", "நிறுத்துங்கள்", "போதும்"}

# The caller says Sahaya's name (as the transcriber may spell it).
WAKE_PATTERN = re.compile(r"(sa+h[aā]+y[aā]*|sahai|sahay|සහාය|සහය|சகாய|சஹாய|ஸஹாய)", re.IGNORECASE)
STOP_PATTERN = re.compile("|".join(STOP_PHRASES), re.IGNORECASE)


def _clean(text: str) -> str:
    # Remove punctuation only: Sinhala/Tamil vowel signs are not "word" characters, so they must be kept explicitly.
    return " ".join(re.sub(r"[.,!?;:\"“”‘’()\[\]{}…\-–—]", " ", text.lower()).split())


def is_stop_request(text: str) -> bool:
    cleaned = _clean(text)
    if STOP_PATTERN.search(cleaned):
        return True
    words = cleaned.split()
    return len(words) <= 3 and any(w in SHORT_STOP_WORDS for w in words)


def is_wake_call(text: str) -> bool:
    return bool(WAKE_PATTERN.search(text))


class QuietMode:
    """The shared switch, plus the two processors that use it."""

    def __init__(self):
        self.quiet = False
        self.listener = QuietListener(self)
        self.gate = QuietGate(self)

    async def hear(self, text: str):
        if self.quiet:
            if is_wake_call(text):
                self.quiet = False
                logger.info("Quiet mode OFF: caller said Sahaya's name")
            return
        # "Sahaya, stop talking" still means stop; "Sahaya, help me" does not.
        if is_stop_request(text):
            self.quiet = True
            logger.info("Quiet mode ON: caller asked Sahaya to stop talking")
            await self.gate.silence_now()


class QuietListener(FrameProcessor):
    """Reads the caller's transcribed words on their way upstream from the LLM."""

    def __init__(self, mode: QuietMode):
        super().__init__(name="QuietListener")
        self._mode = mode

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, TranscriptionFrame) and direction == FrameDirection.UPSTREAM and frame.text:
            await self._mode.hear(frame.text)
        await self.push_frame(frame, direction)


class QuietGate(FrameProcessor):
    """Drops Sahaya's voice and words while quiet mode is on."""

    def __init__(self, mode: QuietMode):
        super().__init__(name="QuietGate")
        self._mode = mode

    async def silence_now(self):
        # Cut off anything Sahaya is already saying (clears audio queued for the speaker).
        await self.broadcast_interruption()

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if (self._mode.quiet and direction == FrameDirection.DOWNSTREAM
                and isinstance(frame, (OutputAudioRawFrame, LLMTextFrame, TTSTextFrame))):
            return  # swallowed: the caller asked for silence
        await self.push_frame(frame, direction)
