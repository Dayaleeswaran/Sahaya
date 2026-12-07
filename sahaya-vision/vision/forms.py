"""prefill_form: print citizen details onto official PDF forms using PyMuPDF.

Uses pymupdf.Page.insert_htmlbox() with Noto Sans Sinhala / Noto Sans Tamil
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


def _font_css_and_archive() -> tuple[str, fitz.Archive | None]:
    """Build @font-face CSS + PyMuPDF Archive so Noto Sinhala/Tamil fonts load on Windows."""
    rules: list[str] = []
    families: list[str] = []
    archive = None
    if _FONTS_DIR.exists():
        ttfs = sorted(_FONTS_DIR.glob("*.ttf"))
        if ttfs:
            archive = fitz.Archive(_FONTS_DIR)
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
    resolved_id = _SERVICE_TEMPLATE_ALIASES.get(service_id, service_id)
    default_template = _FORMS_DIR / f"{resolved_id}.pdf"
    coord_map = FORM_FIELD_COORDS.get(service_id) or FORM_FIELD_COORDS.get(resolved_id, {})

    if template_pdf is not None:
        doc = fitz.open(stream=template_pdf, filetype="pdf") if isinstance(template_pdf, (bytes, bytearray)) else fitz.open(template_pdf)
    elif default_template.exists():
        doc = fitz.open(default_template)
    else:
        doc = None

    css, archive = _font_css_and_archive()

    if doc is not None and coord_map:
        normalized = _normalize_drp_fields(service_id, fields)
        filled_count = 0
        for key, value in normalized.items():
            if key in coord_map and value:
                page_idx, rect_coords = coord_map[key]
                if page_idx < len(doc):
                    rect = fitz.Rect(*rect_coords)
                    doc[page_idx].insert_htmlbox(rect, f"<div>{escape(str(value))}</div>", css=css, archive=archive)
                    filled_count += 1
        out = doc.tobytes()
        doc.close()
        logger.info(f"prefill_form(service={service_id}, mode='template', filled={filled_count}) -> {len(out)} bytes")
        return out

    if doc is not None:
        doc.close()
    out_doc = fitz.open()
    page = out_doc.new_page(width=595, height=842)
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
    page.insert_htmlbox(fitz.Rect(40, 40, 555, 800), html, css=css, archive=archive)
    out = out_doc.tobytes()
    out_doc.close()
    logger.info(
        f"prefill_form(service={service_id}, mode='review_sheet', keys={list(fields.keys())}) -> "
        f"{len(out)} bytes (values={mask_nics_in_text(str(len(fields)))} fields)"
    )
    return out
