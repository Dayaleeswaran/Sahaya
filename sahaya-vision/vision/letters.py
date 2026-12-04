"""explain_letter: plain-language explanation of official Sri Lankan letters."""

from pathlib import Path
from typing import Literal

from google.genai import types
from loguru import logger
from pydantic import BaseModel, Field

from vision.client import DEFAULT_VISION_MODEL, get_client
from vision.privacy import image_to_part, mask_nics_in_text

_LANG_NAMES = {
    "si": "Sinhala (සිංහල)",
    "ta": "Tamil (தமிழ்)",
    "en": "English",
}


class LetterExplanationSchema(BaseModel):
    summary: str = Field(description="Plain-language explanation of what the letter is about.")
    deadline: str = Field(description="Any stated deadline or appointment date, or 'None stated' if not found.")
    action: str = Field(description="Clear next step(s) the citizen needs to take.")
    quote: str = Field(description="Short exact quote from the letter supporting the action/deadline.")


_EXPLAIN_PROMPT = """\
You are helping a Sri Lankan citizen understand an official government letter.
Respond in {language_name} using simple, respectful, everyday language (easy for elderly citizens to follow).

Rules:
- Base everything ONLY on what is clearly readable in the image.
- If any part is blurry or unreadable, say so clearly instead of guessing.
- Never include full NIC numbers in your summary.
- Extract:
  1. summary: What this letter means in plain words.
  2. deadline: Exact date/time limit if stated, otherwise "None stated".
  3. action: What the citizen should do next.
  4. quote: A short verbatim line from the letter (in its original language) that states the key action or deadline.
"""


def explain_letter(image: bytes | str | Path, lang: Literal["si", "ta", "en"] = "en") -> dict:
    """Explain an official letter photo in Sinhala, Tamil, or English."""
    lang_name = _LANG_NAMES.get(lang, _LANG_NAMES["en"])
    part = image_to_part(image)

    response = get_client().models.generate_content(
        model=DEFAULT_VISION_MODEL,
        contents=[_EXPLAIN_PROMPT.format(language_name=lang_name), part],
        config=types.GenerateContentConfig(
            temperature=0,
            response_mime_type="application/json",
            response_schema=LetterExplanationSchema,
        ),
    )

    parsed = LetterExplanationSchema.model_validate_json(response.text)
    logger.info(f"explain_letter(lang={lang}) -> deadline={mask_nics_in_text(parsed.deadline)!r}")
    return {
        "summary": mask_nics_in_text(parsed.summary),
        "deadline": mask_nics_in_text(parsed.deadline),
        "action": mask_nics_in_text(parsed.action),
        "quote": mask_nics_in_text(parsed.quote),
    }
