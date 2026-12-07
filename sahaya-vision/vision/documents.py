"""check_documents: Gemini Vision document readiness check for Sahaya.

Checks presence and legibility only (present / retake / missing) for the three
pilot services. Never claims to verify document authenticity.
"""

import json
from pathlib import Path
from typing import Literal

from google.genai import types
from loguru import logger
from pydantic import BaseModel, Field

from vision.client import DEFAULT_VISION_MODEL, get_client
from vision.privacy import image_to_part, mask_nics_in_text

_KB_RECORDS_PATH = Path(__file__).resolve().parents[2] / "sahaya-voice" / "kb" / "records.json"

_FALLBACK_REQUIREMENTS: dict[str, list[str]] = {
    "nic_lost": [
        "Police report about the lost NIC",
        "Birth certificate (original or certified copy)",
        "Recent passport-size photographs",
        "Grama Niladhari certified application form",
    ],
    "birth_certificate_copy": [
        "Completed request form for certified birth certificate copy",
        "Applicant's National Identity Card (NIC)",
    ],
    "business_registration": [
        "Owner's National Identity Card (NIC)",
        "Proof of business address (utility bill, deed, or lease)",
        "Grama Niladhari certificate for business premises",
        "Completed business registration application form",
    ],
}

_SERVICE_ALIASES = {
    "nic_replacement": "nic_lost",
}


def load_service_requirements() -> dict[str, list[str]]:
    """Load required document lists from sahaya-voice/kb/records.json (with fallback)."""
    reqs = dict(_FALLBACK_REQUIREMENTS)
    if _KB_RECORDS_PATH.exists():
        records = json.loads(_KB_RECORDS_PATH.read_text(encoding="utf-8"))
        for rec in records:
            docs = rec.get("documents") or []
            if rec.get("status") == "approved" and docs:
                reqs[rec["id"]] = docs
    return reqs


SERVICE_REQUIREMENTS: dict[str, list[str]] = load_service_requirements()

READINESS_DISCLAIMER = (
    "Readiness and legibility check only — does not verify document authenticity. "
    "Final verification happens at the Divisional Secretariat."
)


class DocumentItem(BaseModel):
    document: str = Field(description="Name of the required document.")
    status: Literal["present", "retake", "missing"] = Field(
        description="'present' if clearly readable, 'retake' if blurry/cropped/glare, 'missing' if not provided."
    )
    reason: str = Field(description="Short plain-language reason, especially for retake or missing.")


class DocumentCheckSchema(BaseModel):
    items: list[DocumentItem]
    warnings: list[str] = Field(
        default_factory=list,
        description="Any consistency issues noticed (e.g., mismatched birth dates or invalid NIC format). Never guess.",
    )


_CHECK_PROMPT = """\
You are checking document readiness for a Sri Lankan government service: "{service_id}".
Required documents for this service:
{requirements}

Inspect the attached image(s) carefully and classify EACH required document as:
- "present": The document is clearly visible and key text/fields are legible.
- "retake": A document appears to be present, but is blurry, cut off, too dark, or has glare so key text cannot be read reliably.
- "missing": No image shows this document.

Also check for obvious consistency/format issues (e.g., mismatched dates of birth across documents, or an invalid Sri Lankan NIC format).
Rules:
- NEVER claim a document is genuine or authentic.
- NEVER guess unreadable text; mark it "retake".
- Do NOT include full NIC numbers in your output.
"""


def check_documents(images: list[bytes | str | Path], service_id: str) -> dict:
    """Check citizen document photos for presence and legibility.

    Args:
        images: List of in-memory image bytes or local sample file paths.
        service_id: A record id from kb/records.json (e.g. 'nic_lost', 'birth_certificate_copy').
    """
    resolved_id = _SERVICE_ALIASES.get(service_id, service_id)
    reqs_map = load_service_requirements()
    if resolved_id not in reqs_map:
        raise ValueError(f"Unknown service_id: {service_id!r}. Expected one of {sorted(reqs_map)}")

    reqs = reqs_map[resolved_id]
    if not images:
        return {
            "service_id": service_id,
            "present": [],
            "retake": [],
            "missing": reqs,
            "warnings": ["No document images were provided."],
            "disclaimer": READINESS_DISCLAIMER,
        }

    parts: list[types.Part | str] = [
        _CHECK_PROMPT.format(
            service_id=service_id,
            requirements="\n".join(f"- {r}" for r in reqs),
        )
    ]
    for img in images:
        parts.append(image_to_part(img))

    response = get_client().models.generate_content(
        model=DEFAULT_VISION_MODEL,
        contents=parts,
        config=types.GenerateContentConfig(
            temperature=0,
            response_mime_type="application/json",
            response_schema=DocumentCheckSchema,
        ),
    )

    parsed = DocumentCheckSchema.model_validate_json(response.text)
    present = [item.document for item in parsed.items if item.status == "present"]
    retake = [
        {"document": item.document, "reason": mask_nics_in_text(item.reason)}
        for item in parsed.items
        if item.status == "retake"
    ]
    missing = [item.document for item in parsed.items if item.status == "missing"]
    warnings = [mask_nics_in_text(w) for w in parsed.warnings]

    logger.info(
        f"check_documents(service={service_id}, images={len(images)}) -> "
        f"present={len(present)}, retake={len(retake)}, missing={len(missing)}"
    )
    return {
        "service_id": service_id,
        "present": present,
        "retake": retake,
        "missing": missing,
        "warnings": warnings,
        "disclaimer": READINESS_DISCLAIMER,
    }
