"""Common document commands for messaging channels."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.services.vision import check_documents, explain_letter
from app.services.vision.documents import LANGUAGES, available_services
from app.services.vision.errors import VisionError
from app.services.vision.forms import FORM_FIELDS
from app.services.vision.workflow import create_pdf

HELP = (
    "Attach a JPEG, PNG, or WebP image up to 5 MB with one of these captions:\n"
    "/explain en (or si / ta) — explain an official letter\n"
    "/check nic_lost en — check the photo against a service checklist\n"
    "Send /vision for service IDs and PDF commands."
)


@dataclass(frozen=True)
class VisionReply:
    text: str
    pdf: bytes | None = None
    filename: str | None = None


async def respond_to_attachment(caption: str, download: Callable[[], Awaitable[bytes]]) -> VisionReply:
    action, *args = caption.strip().split() or [""]
    match action.lower():
        case "/explain" if len(args) <= 1:
            lang = args[0].lower() if args else "en"
            if lang not in LANGUAGES:
                return VisionReply("Choose en for English, si for Sinhala, or ta for Tamil.")
            result = await explain_letter(await download(), lang)
            sections = [
                f"{label}: {result[key]}" for key, label in
                (("summary", "Summary"), ("action", "Next step"), ("deadline", "Deadline"), ("quote", "From the letter"))
                if result.get(key)
            ]
            return VisionReply("\n\n".join(sections))
        case "/check" if 1 <= len(args) <= 2:
            service_id = args[0].lower()
            lang = args[1].lower() if len(args) == 2 else "en"
            if lang not in LANGUAGES:
                return VisionReply("Choose en for English, si for Sinhala, or ta for Tamil.")
            if not any(service["id"] == service_id for service in available_services()):
                return VisionReply("Choose a service from the list shown by /vision.")
            result = await check_documents([await download()], service_id, lang)
            sections = ["Present", *[f"• {item}" for item in result["present"]], "Retake"]
            sections.extend(f"• {item['document']}: {item['reason']}" for item in result["retake"])
            sections.extend(["Missing", *[f"• {item}" for item in result["missing"]]])
            sections.extend(result["warnings"])
            sections.append(result["disclaimer"])
            return VisionReply("\n".join(sections))
        case _:
            return VisionReply(HELP)


async def respond_to_form(text: str) -> VisionReply | None:
    line, *entries = text.strip().splitlines() or [""]
    command, _, service = line.partition(" ")
    if command.lower() == "/vision":
        services = ", ".join(item["id"] for item in available_services())
        fields = ", ".join(FORM_FIELDS)
        return VisionReply(
            f"{HELP}\n\nService IDs: {services}\n\n"
            "For a PDF, send /prefill nic_lost (also nic_first_time or nic_damaged) "
            f"and one key=value per line.\nExample:\n/prefill nic_lost\nname_en_given=Sample\n\nForm keys: {fields}"
        )
    if command.lower() != "/prefill":
        return None
    fields = {}
    for entry in entries:
        if not entry.strip():
            continue
        key, sep, value = entry.partition("=")
        name = key.strip().lower()
        if not sep or name not in FORM_FIELDS or name in fields:
            raise VisionError("Use one supported key=value per line. Send /vision for the field list.")
        fields[name] = value.strip()
    result = await create_pdf(service.strip().lower(), fields)
    caption = (
        "Review this filled PDF against the official instructions before submitting it."
        if result.kind == "filled-form"
        else "This PDF is a review sheet. Transfer the details to the official form."
    )
    return VisionReply(caption, result.data, result.filename)
