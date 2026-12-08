"""Officer screen API: review, edit and approve knowledge-base records, draft a record from a notice, test search.

Access needs OFFICER_PASSWORD in .env (without it the officer API is switched off). A login returns a signed token
valid for OFFICER_SESSION_HOURS (default 8). Approvals never store a person's name: always "Sahaya officer".
Every change is appended to data/kb/audit.jsonl (time, action, record id, changed fields).
"""

import asyncio
import base64
import binascii
import copy
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from collections import defaultdict, deque
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from loguru import logger
from pydantic import BaseModel, Field, StringConstraints

from app.services import kb

router = APIRouter(prefix="/api/officer", tags=["officer"])
log = logger.bind(service="officer")

AUDIT_FILE = kb.KB_DIR / "audit.jsonl"
EDITABLE = ("service", "applies_when", "steps", "documents", "fees", "where_to_apply", "processing_time", "office",
            "forms", "keywords", "source_title", "source_url")
LOGIN_LIMIT = 5          # failed logins per IP …
LOGIN_WINDOW = 5 * 60    # … within this many seconds, then wait until the window passes

_process_secret = secrets.token_bytes(32)
_failures: dict[str, deque] = defaultdict(deque)
_save_lock = asyncio.Lock()


# ---------------------------------------------------------------------------------------------- access
def _password() -> str | None:
    return os.getenv("OFFICER_PASSWORD") or None


def _secret() -> bytes:
    configured = os.getenv("OFFICER_SECRET")
    return configured.encode() if configured else _process_secret


def _sign(payload: bytes) -> str:
    return base64.urlsafe_b64encode(hmac.new(_secret(), payload, hashlib.sha256).digest()).decode().rstrip("=")


def make_token(hours: float | None = None) -> str:
    hours = hours if hours is not None else float(os.getenv("OFFICER_SESSION_HOURS", "8"))
    payload = json.dumps({"exp": int(time.time() + hours * 3600), "n": secrets.token_hex(8)}).encode()
    body = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    return f"{body}.{_sign(payload)}"


def _token_ok(token: str) -> bool:
    try:
        body, signature = token.split(".", 1)
        payload = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        if not hmac.compare_digest(signature, _sign(payload)):
            return False
        return json.loads(payload)["exp"] > time.time()
    except (ValueError, KeyError, TypeError, binascii.Error, json.JSONDecodeError):
        return False


def _enabled():
    if not _password():
        raise HTTPException(503, "The officer screen is switched off. Set OFFICER_PASSWORD in .env to turn it on.")


def require_officer(authorization: Annotated[str | None, Header()] = None):
    _enabled()
    token = (authorization or "").removeprefix("Bearer ").strip()
    if not token or not _token_ok(token):
        raise HTTPException(401, "Please sign in again.")


class Login(BaseModel):
    password: Annotated[str, StringConstraints(min_length=1, max_length=200)]


@router.post("/login")
async def login(body: Login, request: Request) -> dict:
    _enabled()
    ip = request.client.host if request.client else "unknown"
    recent = _failures[ip]
    while recent and recent[0] < time.time() - LOGIN_WINDOW:
        recent.popleft()
    if len(recent) >= LOGIN_LIMIT:
        raise HTTPException(429, "Too many attempts. Please wait a few minutes and try again.")
    if not hmac.compare_digest(body.password.encode(), _password().encode()):
        recent.append(time.time())
        log.warning("Officer sign-in failed")
        raise HTTPException(401, "Wrong password.")
    recent.clear()
    log.info("Officer signed in")
    return {"token": make_token()}


@router.get("/status")
async def status() -> dict:
    """Lets the officer screen say whether sign-in is switched on (no secrets)."""
    return {"enabled": bool(_password())}


# ---------------------------------------------------------------------------------------------- records
class FormLink(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    number: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Item = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]


class RecordFields(BaseModel):
    service: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    applies_when: Text = ""
    steps: list[Item] = Field(default_factory=list, max_length=40)
    documents: list[Item] = Field(default_factory=list, max_length=40)
    fees: Text | None = None
    where_to_apply: Text | None = None
    processing_time: Text | None = None
    office: Text | None = None
    forms: list[FormLink] = Field(default_factory=list, max_length=10)
    keywords: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]] = \
        Field(default_factory=list, max_length=40)
    source_title: Text | None = None
    source_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


def _clean(fields: RecordFields) -> dict:
    data = fields.model_dump()
    data["forms"] = [{k: v for k, v in f.items() if v} for f in data["forms"]]
    for key in ("fees", "where_to_apply", "processing_time", "office", "source_title", "source_url"):
        data[key] = data[key] or None
    return data


def _audit(action: str, record_id: str, changed: list[str] | None = None):
    entry = {"at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"), "action": action,
             "record": record_id, "by": kb.APPROVER}
    if changed:
        entry["changed"] = changed
    with AUDIT_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _summary(r: dict) -> dict:
    return {"id": r["id"], "service": r["service"], "status": r["status"], "source_url": r.get("source_url"),
            "verified_on": r.get("verified_on"), "updated_on": r.get("updated_on")}


def _find(records: list[dict], record_id: str) -> dict:
    record = next((r for r in records if r["id"] == record_id), None)
    if record is None:
        raise HTTPException(404, "No such record.")
    return record


def _status_for(record: dict) -> str:
    return "draft" if record.get("source_url") else "needs_source"


def _check(record: dict):
    try:
        kb.validate_record(record, {r["id"] for r in kb.load_records()} | {record["id"]})
    except ValueError as error:
        raise HTTPException(422, str(error).replace(f"Record {record['id']!r}", "This record")) from None


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:48] or "record"


@router.get("/records", dependencies=[Depends(require_officer)])
async def list_records() -> list[dict]:
    return [_summary(r) for r in kb.load_records()]


@router.get("/records/{record_id}", dependencies=[Depends(require_officer)])
async def get_record(record_id: str) -> dict:
    return _find(kb.load_records(), record_id)


@router.put("/records/{record_id}", dependencies=[Depends(require_officer)])
async def update_record(record_id: str, fields: RecordFields) -> dict:
    async with _save_lock:
        records = copy.deepcopy(kb.load_records())
        record = _find(records, record_id)
        data = _clean(fields)
        changed = [k for k in EDITABLE if record.get(k) != data[k]]
        if not changed:
            return record
        record.update(data)
        # Any change to the content means a person has to check it again before it counts as approved.
        record["status"] = _status_for(record)
        record.pop("verified_by", None)
        record.pop("verified_on", None)
        record["updated_on"] = datetime.date.today().isoformat()
        _check(record)
        kb.save_records(records)
        _audit("edit", record_id, changed)
    log.info("Record {} edited ({})", record_id, ", ".join(changed))
    return record


@router.post("/records", status_code=201, dependencies=[Depends(require_officer)])
async def create_record(fields: RecordFields) -> dict:
    async with _save_lock:
        records = copy.deepcopy(kb.load_records())
        base = _slug(fields.service)
        record_id, n = base, 2
        while any(r["id"] == record_id for r in records):
            record_id, n = f"{base}_{n}", n + 1
        record = {"id": record_id, **_clean(fields)}
        record["status"] = _status_for(record)
        record["updated_on"] = datetime.date.today().isoformat()
        _check(record)
        records.append(record)
        kb.save_records(records)
        _audit("create", record_id)
    log.info("Record {} created", record_id)
    return record


@router.post("/records/{record_id}/approve", dependencies=[Depends(require_officer)])
async def approve(record_id: str) -> dict:
    async with _save_lock:
        records = copy.deepcopy(kb.load_records())
        record = _find(records, record_id)
        if record["status"] == "needs_source" or not record.get("source_url"):
            raise HTTPException(409, "Add the official source link before approving.")
        if not record.get("steps") or not record.get("documents"):
            raise HTTPException(409, "Add the steps and the documents before approving.")
        record.update(status="approved", verified_by=kb.APPROVER, verified_on=datetime.date.today().isoformat())
        _check(record)
        kb.save_records(records)
        _audit("approve", record_id)
    log.info("Record {} approved", record_id)
    return record


@router.post("/records/{record_id}/unapprove", dependencies=[Depends(require_officer)])
async def unapprove(record_id: str) -> dict:
    async with _save_lock:
        records = copy.deepcopy(kb.load_records())
        record = _find(records, record_id)
        record["status"] = _status_for(record)
        record.pop("verified_by", None)
        record.pop("verified_on", None)
        kb.save_records(records)
        _audit("unapprove", record_id)
    log.info("Record {} sent back to draft", record_id)
    return record


@router.get("/records/{record_id}/public", dependencies=[Depends(require_officer)])
async def public_view(record_id: str) -> dict:
    """Exactly what citizens get from search for this record (the officer screen's preview)."""
    return kb._public(_find(kb.load_records(), record_id))


# ---------------------------------------------------------------------------------------------- test search
class SearchTest(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]
    lang: Literal["en", "si", "ta"] = "en"


@router.post("/test-search", dependencies=[Depends(require_officer)])
async def test_search(body: SearchTest) -> dict:
    return await kb.search(body.query, body.lang)


# ---------------------------------------------------------------------------------------------- draft from a notice
class NoticeDraft(BaseModel):
    """What Gemini fills in from a notice. Only what the notice says; empty when it doesn't say."""
    service: str = Field(description="Short name of the government service, e.g. 'Replace a lost NIC'")
    applies_when: str = Field(description="Who or which situation this is for, in one sentence")
    steps: list[str] = Field(description="The steps the citizen must follow, in order")
    documents: list[str] = Field(description="Documents the citizen must bring")
    fees: str = Field(description="Fees exactly as written, or empty")
    processing_time: str = Field(description="How long it takes, or empty")
    where_to_apply: str = Field(description="Where to apply / which office, or empty")
    keywords: list[str] = Field(description="5-10 short words or phrases citizens might use, incl. Singlish/Tanglish")


class Notice(BaseModel):
    image_base64: Annotated[str, StringConstraints(max_length=7_500_000)] | None = None   # ~5 MB image
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=12000)] | None = None


NOTICE_PROMPT = """You help a Sri Lankan government officer turn an official notice into a service record for
citizens. Read the notice (image or text) and fill in the fields in clear, simple English. Use ONLY what the notice
says — never add requirements, fees or times that are not in it; leave a field empty if the notice doesn't say.
Translate Sinhala or Tamil notices into English. Do not copy any personal details (names, NIC or phone numbers of
private people)."""


@router.post("/draft-from-notice", dependencies=[Depends(require_officer)])
async def draft_from_notice(body: Notice) -> dict:
    from app.services.vision.client import generate
    from app.services.vision.errors import VisionError
    from app.services.vision.privacy import image_to_part, mask_nics_in_text

    if not body.image_base64 and not body.text:
        raise HTTPException(422, "Add a photo of the notice or paste its text.")
    parts: list = [NOTICE_PROMPT]
    try:
        if body.image_base64:
            data = body.image_base64.split(",", 1)[-1]  # accepts a data: URL too
            parts.append(image_to_part(base64.b64decode(data, validate=True)))
        if body.text:
            parts.append("Notice text:\n" + body.text)
        draft = await generate(parts, NoticeDraft)
    except binascii.Error:
        raise HTTPException(422, "The photo could not be read. Please choose it again.") from None
    except VisionError as error:
        raise HTTPException(error.status, str(error)) from None
    result = draft.model_dump()
    for key, value in result.items():  # no NIC numbers from a notice end up in a record
        result[key] = [mask_nics_in_text(v) for v in value] if isinstance(value, list) else mask_nics_in_text(value)
    log.info("Drafted a record from a notice (not saved)")
    # Never saved here: the officer checks it, adds the official source link, then saves it as a new record.
    return {**result, "fees": result["fees"] or None, "processing_time": result["processing_time"] or None,
            "where_to_apply": result["where_to_apply"] or None, "forms": [], "source_title": None, "source_url": None}
