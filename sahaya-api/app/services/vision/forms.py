"""prefill_form: print citizen details onto official PDF forms using PyMuPDF.

Uses pymupdf.Page.insert_htmlbox() with Noto Sans Sinhala / Noto Sans Tamil
so complex Sinhala and Tamil scripts shape properly.
"""

import os
from html import escape
from pathlib import Path

import pymupdf as fitz
from loguru import logger

from app.settings import API_DIR, WORKSPACE

from .errors import VisionError

_LEGACY_DATA = WORKSPACE / "sahaya-vision" / "data"

# (page_index, (x0, y0, x1, y1)) in PDF points for DRP Form "B" (DRP 1,7,8)
_DRP_FORM_B_COORDS: dict[str, tuple[int, tuple[float, float, float, float]]] = {
    "district": (0, (48, 232, 180, 254)),
    "ds_division": (0, (188, 232, 323, 254)),
    "gn_division": (0, (331, 232, 470, 254)),
    "name_local_family": (0, (202, 424, 565, 444)),
    "name_local_given": (0, (202, 469, 565, 489)),
    "name_local_surname": (0, (202, 509, 565, 528)),
    "name_en_family": (0, (202, 559, 565, 579)),
    "name_en_given": (0, (202, 603, 565, 623)),
    "name_en_surname": (0, (202, 644, 565, 662)),
    "sex_female": (1, (242, 23, 258, 41)),
    "sex_male": (1, (358, 23, 374, 41)),
    "civil_married": (1, (236, 58, 252, 76)),
    "civil_single": (1, (350, 58, 366, 76)),
    "profession": (1, (209, 102, 565, 120)),
    "dob": (1, (61, 169, 196, 187)),
    "birth_cert_no": (1, (248, 169, 565, 187)),
    "birth_place": (1, (213, 198, 565, 216)),
    "birth_division": (1, (213, 226, 565, 244)),
    "birth_district": (1, (213, 254, 565, 272)),
    "address_house_no": (1, (213, 443, 565, 461)),
    "address_street": (1, (213, 537, 565, 555)),
    "address_city": (1, (213, 568, 565, 586)),
    "address_postal_code": (1, (213, 596, 565, 614)),
    "purpose_lost": (2, (273, 165, 290, 184)),
    "purpose_damaged": (2, (552, 207, 568, 226)),
    "lost_nic_no": (2, (365, 255, 565, 273)),
    "police_station": (2, (200, 349, 565, 368)),
    "police_report_date": (2, (365, 386, 502, 404)),
    "mobile": (2, (377, 463, 535, 481)),
    "email": (2, (122, 500, 565, 518)),
}

FORM_FIELD_COORDS: dict[str, dict[str, tuple[int, tuple[float, float, float, float]]]] = {
    "nic_lost": _DRP_FORM_B_COORDS,
    "nic_replacement": _DRP_FORM_B_COORDS,
    "nic_first_time": _DRP_FORM_B_COORDS,
    "nic_damaged": _DRP_FORM_B_COORDS,
}

_SERVICE_TEMPLATE_ALIASES = {
    "nic_replacement": "nic_lost",
}

FORM_FIELDS = {
    key: key.replace("_", " ").capitalize().replace(" en ", " (English) ").replace(" local ", " (local) ")
    for key in _DRP_FORM_B_COORDS
    if not key.startswith(("purpose_", "sex_", "civil_"))
}
FORM_FIELDS.update({
    "name_local_family": "Family name (local script)",
    "name_local_given": "Given name (local script)",
    "name_local_surname": "Surname (local script)",
    "name_en_family": "Family name (English)",
    "name_en_given": "Given name (English)",
    "name_en_surname": "Surname (English)",
    "dob": "Date of birth",
    "lost_nic_no": "Lost NIC number",
    "birth_cert_no": "Birth certificate number",
    "ds_division": "Divisional Secretariat division",
    "gn_division": "Grama Niladhari division",
})


def _asset_dir(name: str) -> Path:
    configured = os.getenv("SAHAYA_VISION_DATA_DIR")
    if configured:
        return API_DIR / configured / name
    new_path = API_DIR / "data" / "vision" / name
    return new_path if new_path.is_dir() else _LEGACY_DATA / name


def template_path(service_id: str) -> Path | None:
    if service_id not in FORM_FIELD_COORDS:
        return None
    resolved_id = _SERVICE_TEMPLATE_ALIASES.get(service_id, service_id)
    for name in (resolved_id, "drp-form-b"):
        path = _asset_dir("forms") / f"{name}.pdf"
        if path.is_file():
            return path
    return None


def _font_css_and_archive() -> tuple[str, fitz.Archive | None]:
    """Build @font-face CSS + PyMuPDF Archive so Noto Sinhala/Tamil fonts load on Windows."""
    rules: list[str] = []
    families: list[str] = []
    archive = None
    fonts = _asset_dir("fonts")
    if fonts.is_dir():
        ttfs = sorted(fonts.glob("*.ttf"))
        if ttfs:
            archive = fitz.Archive(fonts)
            for idx, font_file in enumerate(ttfs):
                fam = f"SahayaFont{idx}"
                rules.append(f"@font-face {{ font-family: '{fam}'; src: url('{font_file.name}'); }}")
                families.append(f"'{fam}'")
    families.append("sans-serif")
    body_font = ", ".join(families)
    css = "\n".join(rules) + f"\nbody {{ font-family: {body_font}; font-size: 9.5pt; color: #0b2d6b; margin: 0; }}"
    return css, archive


def _normalize_drp_fields(service_id: str, fields: dict[str, str]) -> dict[str, str]:
    """Expand convenience fields (sex, civil_status, service_id) into DRP Form B checkbox keys."""
    out = dict(fields)
    sex = (out.pop("sex", "") or "").strip().lower()
    if sex == "female":
        out["sex_female"] = "✓"
    elif sex == "male":
        out["sex_male"] = "✓"

    civil = (out.pop("civil_status", "") or "").strip().lower()
    if civil == "married":
        out["civil_married"] = "✓"
    elif civil == "single":
        out["civil_single"] = "✓"

    if service_id in ("nic_lost", "nic_replacement"):
        out.setdefault("purpose_lost", "✓")
    elif service_id == "nic_damaged":
        out.setdefault("purpose_damaged", "✓")
    return out


def prefill_form(
    service_id: str,
    fields: dict[str, str],
    template_pdf: bytes | str | Path | None = None,
) -> bytes:
    """Pre-fill an official PDF form (or generate a reviewable summary sheet) and return PDF bytes."""
    if service_id not in FORM_FIELD_COORDS:
        raise VisionError("PDF pre-fill is available for the listed NIC services.", 422)
    if not fields or len(fields) > len(FORM_FIELDS) or any(key not in FORM_FIELDS for key in fields):
        raise VisionError("Enter at least one supported form field.", 422)
    fields = {key: text.strip() for key, text in fields.items() if text.strip()}
    if not fields or any(len(text) > 200 for text in fields.values()):
        raise VisionError("Enter at least one value and keep each value to 200 characters or fewer.", 422)
    css, archive = _font_css_and_archive()
    if template_pdf is not None:
        normalized = _normalize_drp_fields(service_id, fields)
        try:
            source = (fitz.open(stream=template_pdf, filetype="pdf")
                      if isinstance(template_pdf, bytes) else fitz.open(template_pdf))
            with source as doc:
                for key, value in normalized.items():
                    page_idx, coords = FORM_FIELD_COORDS[service_id][key]
                    rect = fitz.Rect(*coords)
                    if page_idx >= len(doc) or not doc[page_idx].rect.contains(rect):
                        raise VisionError("The configured PDF does not match the form layout.", 503)
                    spare, _ = doc[page_idx].insert_htmlbox(
                        rect, f"<div>{escape(value)}</div>", css=css, archive=archive, scale_low=0.7
                    )
                    if spare < 0:
                        raise VisionError(f"Shorten the value for {FORM_FIELDS.get(key, 'this field')}.", 422)
                result = doc.tobytes()
        except (OSError, RuntimeError, ValueError):
            raise VisionError("The configured form template could not be read.", 503) from None
        logger.bind(service="vision").info("Filled a PDF template for {} ({} fields)", service_id, len(fields))
        return result

    entries = list(fields.items())
    with fitz.open() as doc:
        for offset in range(0, len(entries), 8):
            page = doc.new_page(width=595, height=842)
            rows = "".join(
                f"<tr><td>{escape(FORM_FIELDS[key])}</td><td>{escape(value)}</td></tr>"
                for key, value in entries[offset:offset + 8]
            )
            html = (
                "<h2>Sahaya form review sheet</h2>"
                "<p>Transfer these details to the official form. This sheet is for review only.</p>"
                f"<table>{rows}</table>"
            )
            page.insert_htmlbox(
                fitz.Rect(40, 40, 555, 800), html,
                css=css + "td { padding: 6px; border: 1px solid #ccc; }",
                archive=archive,
            )
        result = doc.tobytes()
    logger.bind(service="vision").info("Created a review sheet for {} ({} fields)", service_id, len(fields))
    return result
