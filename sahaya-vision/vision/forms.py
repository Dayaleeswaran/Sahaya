"""prefill_form: print citizen details onto official PDF forms using PyMuPDF.

Uses fitz.Page.insert_htmlbox() with Noto Sans / Noto Sans Sinhala / Noto Sans Tamil
so complex Sinhala and Tamil scripts shape properly.
"""

from html import escape
from pathlib import Path

import pymupdf as fitz
from loguru import logger

from vision.privacy import mask_nics_in_text

_DATA_DIR = Path(__file__).resolve().parents[1] / "data"
_FORMS_DIR = _DATA_DIR / "forms"
_FONTS_DIR = _DATA_DIR / "fonts"

# Coordinate maps (x0, y0, x1, y1 in PDF points) for blank official templates in data/forms/.
# Populate exact coordinates once the blank PDFs for each service are placed in data/forms/.
FORM_FIELD_COORDS: dict[str, dict[str, tuple[float, float, float, float]]] = {
    "nic_replacement": {},
    "birth_certificate_copy": {},
    "business_registration": {},
}


def _font_css() -> str:
    """Build @font-face CSS if Noto Sinhala/Tamil TTF files are present in data/fonts/."""
    rules: list[str] = []
    if _FONTS_DIR.exists():
        for font_file in sorted(_FONTS_DIR.glob("*.ttf")):
            uri = font_file.as_uri()
            rules.append(f"@font-face {{ font-family: 'SahayaFont'; src: url('{uri}'); }}")
    body_font = "'SahayaFont', sans-serif" if rules else "sans-serif"
    return "\n".join(rules) + f"\nbody {{ font-family: {body_font}; font-size: 11pt; color: #111; }}"


def prefill_form(
    service_id: str,
    fields: dict[str, str],
    template_pdf: bytes | str | Path | None = None,
) -> bytes:
    """Pre-fill an official PDF form (or generate a reviewable summary sheet) and return PDF bytes.

    Args:
        service_id: 'nic_replacement', 'birth_certificate_copy', or 'business_registration'.
        fields: Mapping of field names to citizen-reviewed values.
        template_pdf: Optional blank PDF path or bytes. Defaults to data/forms/<service_id>.pdf if present.
    """
    default_template = _FORMS_DIR / f"{service_id}.pdf"
    coord_map = FORM_FIELD_COORDS.get(service_id, {})

    if template_pdf is not None:
        doc = fitz.open(stream=template_pdf, filetype="pdf") if isinstance(template_pdf, (bytes, bytearray)) else fitz.open(template_pdf)
    elif default_template.exists():
        doc = fitz.open(default_template)
    else:
        doc = None

    css = _font_css()

    if doc is not None and coord_map:
        page = doc[0]
        for key, value in fields.items():
            if key in coord_map and value:
                rect = fitz.Rect(*coord_map[key])
                page.insert_htmlbox(rect, f"<p>{escape(str(value))}</p>", css=css)
        out = doc.tobytes()
        doc.close()
        logger.info(f"prefill_form(service={service_id}, mode='template') -> {len(out)} bytes")
        return out

    # Fallback: clean A4 review sheet (useful before exact blank PDF coordinates are mapped)
    if doc is not None:
        doc.close()
    out_doc = fitz.open()
    page = out_doc.new_page(width=595, height=842)  # A4
    rows = "".join(
        f"<tr><td style='padding:6px 10px;border:1px solid #ccc;font-weight:bold;width:35%;'>{escape(str(k))}</td>"
        f"<td style='padding:6px 10px;border:1px solid #ccc;'>{escape(str(v))}</td></tr>"
        for k, v in fields.items()
    )
    html = (
        f"<h2>Sahaya — Pre-filled Form Review ({escape(service_id)})</h2>"
        f"<p style='font-size:9pt;color:#555;'>Please review all details carefully before submitting at the office.</p>"
        f"<table style='width:100%;border-collapse:collapse;'>{rows}</table>"
    )
    page.insert_htmlbox(fitz.Rect(40, 40, 555, 800), html, css=css)
    out = out_doc.tobytes()
    out_doc.close()
    logger.info(
        f"prefill_form(service={service_id}, mode='review_sheet', keys={list(fields.keys())}) -> "
        f"{len(out)} bytes (values={mask_nics_in_text(str(len(fields)))} fields)"
    )
    return out
