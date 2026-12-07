"""Privacy, NIC validation/masking, and in-memory image helpers for Sahaya.

All citizen images are handled strictly in memory (never written to disk),
and NIC numbers are masked before appearing in logs.
"""

import io
import re
from pathlib import Path

from google.genai import types
from PIL import Image, ImageOps, UnidentifiedImageError

from .errors import VisionError

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000

# Old format: 9 digits + V/X (e.g. 951234567V)
# New format: 12 digits (e.g. 199512304567)
_OLD_NIC_RE = re.compile(r"^(?P<yy>\d{2})(?P<ddd>\d{3})\d{4}[VvXx]$")
_NEW_NIC_RE = re.compile(r"^(?P<yyyy>(?:19|20)\d{2})(?P<ddd>\d{3})\d{5}$")
_ANY_NIC_RE = re.compile(r"\b(?:\d{9}[VvXx]|(?:19|20)\d{10})\b")


def validate_nic(nic: str) -> dict:
    """Validate a Sri Lankan NIC (old 9-digit+V/X or new 12-digit) without storing it."""
    cleaned = re.sub(r"\s+", "", nic or "").upper()
    m_old = _OLD_NIC_RE.match(cleaned)
    if m_old:
        day_code = int(m_old.group("ddd"))
        valid_day = (1 <= day_code <= 366) or (501 <= day_code <= 866)
        return {
            "valid": valid_day,
            "format": "old" if valid_day else "invalid",
            "masked": mask_nic(cleaned),
            "reason": None if valid_day else "Day-of-year digits out of range (1-366 or 501-866).",
        }

    m_new = _NEW_NIC_RE.match(cleaned)
    if m_new:
        day_code = int(m_new.group("ddd"))
        valid_day = (1 <= day_code <= 366) or (501 <= day_code <= 866)
        return {
            "valid": valid_day,
            "format": "new" if valid_day else "invalid",
            "masked": mask_nic(cleaned),
            "reason": None if valid_day else "Day-of-year digits out of range (1-366 or 501-866).",
        }

    return {
        "valid": False,
        "format": "invalid",
        "masked": mask_nic(cleaned) if cleaned else "",
        "reason": "Expected 9 digits + V/X (old) or 12 digits starting with birth year (new).",
    }


def mask_nic(nic: str) -> str:
    """Mask the middle digits of an NIC so it is safe for logs."""
    cleaned = re.sub(r"\s+", "", nic or "").upper()
    if len(cleaned) == 10:
        return f"{cleaned[:2]}*****{cleaned[7:]}"
    if len(cleaned) == 12:
        return f"{cleaned[:4]}******{cleaned[10:]}"
    if len(cleaned) <= 4:
        return "*" * len(cleaned)
    return f"{cleaned[:2]}{'*' * (len(cleaned) - 4)}{cleaned[-2:]}"


def mask_nics_in_text(text: str) -> str:
    """Replace any Sri Lankan NICs found in free text with masked versions."""
    return _ANY_NIC_RE.sub(lambda m: mask_nic(m.group(0)), text or "")


def image_to_part(image: bytes | str | Path, max_side: int = 1600) -> types.Part:
    """Convert raw bytes or a local test file path into an in-memory Gemini Part.

    Never writes citizen uploads to disk. Normalizes large images in memory to JPEG
    to keep payloads fast and consistent.
    """
    if isinstance(image, (str, Path)):
        raw = Path(image).read_bytes()
    elif isinstance(image, (bytes, bytearray)):
        raw = bytes(image)
    else:
        raise TypeError(f"Unsupported image type: {type(image).__name__}")

    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise VisionError("Choose a non-empty image of 5 MB or less.", 413)
    try:
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as source:
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise VisionError("This image is too large. Please resize it and try again.", 413)
            img = ImageOps.exif_transpose(source).convert("RGB")
            img.thumbnail((max_side, max_side))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=88)
            return types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        raise VisionError("Use a readable JPEG, PNG, or WebP image.", 415) from None


if __name__ == "__main__":
    for sample in ["951234567V", "199562304567", "12345"]:
        print(sample, "->", validate_nic(sample))
    print("Log line:", mask_nics_in_text("Applicant NIC 199562304567 and old 951234567V"))
