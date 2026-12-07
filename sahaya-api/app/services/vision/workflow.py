"""Shared vision workflow metadata and PDF results."""

from dataclasses import dataclass

from starlette.concurrency import run_in_threadpool

from .documents import MAX_IMAGES, available_services
from .forms import FORM_FIELDS, FORM_FIELD_COORDS, prefill_form, template_path
from .privacy import MAX_IMAGE_BYTES


@dataclass(frozen=True)
class PdfResult:
    data: bytes
    filename: str
    kind: str


def options() -> dict:
    services = available_services()
    fields = [{"id": key, "label": label} for key, label in FORM_FIELDS.items()]
    return {
        "services": services,
        "forms": [
            {**service, "fields": fields, "template_available": template_path(service["id"]) is not None}
            for service in services
            if service["id"] in FORM_FIELD_COORDS
        ],
        "max_files": MAX_IMAGES,
        "max_file_bytes": MAX_IMAGE_BYTES,
    }


async def create_pdf(service_id: str, fields: dict[str, str]) -> PdfResult:
    def render() -> PdfResult:
        template = template_path(service_id)
        kind = "filled-form" if template else "review-sheet"
        data = prefill_form(service_id, fields, template)
        return PdfResult(data=data, filename=f"sahaya-{service_id}-{kind}.pdf", kind=kind)

    return await run_in_threadpool(render)
