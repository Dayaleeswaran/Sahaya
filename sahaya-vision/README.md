# Sahaya Vision (Paul)

Document understanding, official form pre-fill, and privacy safeguards for **Sahaya**.

## Modules (`vision/`)

| File | Purpose |
|---|---|
| `client.py` | Gemini client using the API's Vertex AI or API-key configuration |
| `privacy.py` | Sri Lankan NIC validation, NIC masking for logs, and in-memory image loading (no disk storage) |
| `documents.py` | `check_documents(images, service_id)` -> `present` / `retake` / `missing` readiness check |
| `letters.py` | `explain_letter(image, lang)` -> plain-language `summary`, `deadline`, `action`, `quote` |
| `forms.py` | `prefill_form(service_id, fields)` -> print-ready `pdf_bytes` via PyMuPDF (`insert_htmlbox`) |

## Setup & Local Testing

From `sahaya-api` (using its existing `.venv`):

```powershell
.venv\Scripts\python -m pip install -e ..\sahaya-vision
```

Then run any module directly against synthetic samples in `data/`:

```powershell
.venv\Scripts\python ..\sahaya-vision\vision\privacy.py
```

## Privacy Rules
- **Synthetic data only** in `data/` — never commit real NICs, birth certificates, or personal letters.
- Citizen images are processed in memory and **never stored to disk**.
- `check_documents` checks presence and legibility only, **never authenticity**.
