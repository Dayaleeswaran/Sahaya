"""Official application forms: download the PDF from the government website and send it with the official link.

Only forms listed in a knowledge-base record can be sent (the model passes a record id, never a URL), and only from
https://….gov.lk sites — the link is checked again after any redirect. If the download fails, the user gets the
official link instead. Downloads are cached in kb/forms_cache/ for FORM_CACHE_DAYS.

Test:  python forms.py nic_lost      (downloads the forms of that record and prints what would be sent)
"""

import asyncio
import hashlib
import os
import re
import sys
import time
from collections.abc import Awaitable, Callable

import httpx
from loguru import logger

from . import kb

CACHE_DIR = kb.KB_DIR / "forms_cache"
MAX_BYTES = 15 * 1024 * 1024          # Telegram and phones handle this easily; official forms are 0.1–5 MB
CACHE_DAYS = float(os.getenv("FORM_CACHE_DAYS", "7"))
TIMEOUT = float(os.getenv("FORM_TIMEOUT", "25"))
MAX_FORMS = 3                          # never flood the chat

SendFile = Callable[[bytes, str, str], Awaitable[None]]   # (pdf bytes, file name, caption)
SendText = Callable[[str], Awaitable[None]]


def forms_of(record_id: str) -> tuple[dict | None, list[dict]]:
    """The record (only if Sahaya may use it) and its official forms."""
    record = kb.get_record(record_id)
    if not record or not kb.usable(record):
        return None, []
    return record, list(record.get("forms") or [])


NOT_FOUND_REASON = ("No service has been found yet in this conversation, so Sahaya doesn't know which form to send. "
                    "Ask the user which service the form is for (e.g. a lost NIC), call search_gov_kb, then call "
                    "send_form again. Sending forms to this chat IS possible — don't say you can't or have no access.")


def resolve(record_id: str, fallback: str = "") -> str:
    """Which record to send forms for: the given record_id if it names a usable record (case, spaces and dashes
    don't matter), otherwise the fallback — the service last discussed with this user."""
    rid = (record_id or "").strip().lower().replace(" ", "_").replace("-", "_")
    if rid and forms_of(rid)[0] is not None:
        return rid
    return fallback or rid


def choose(forms: list[dict], which: str = "") -> list[dict]:
    """All forms of the record, or only those whose name/number matches what the user asked for."""
    w = (which or "").strip().lower()
    if not w or w in ("all", "form", "forms", "the form", "application"):
        return forms[:MAX_FORMS]
    words = [x for x in re.split(r"\W+", w) if len(x) > 2]
    hits = [f for f in forms if any(x in f"{f['name']} {f.get('number') or ''}".lower() for x in words)]
    return (hits or forms)[:MAX_FORMS]


def _cache_path(url: str):
    return CACHE_DIR / (hashlib.sha256(url.encode()).hexdigest()[:20] + ".pdf")


async def fetch(url: str) -> bytes | None:
    """The PDF from the official site (or the cache). None if it isn't a real PDF from a .gov.lk site."""
    if not kb.is_official_url(url):
        logger.warning("Refused a form link that is not an official https://….gov.lk address")
        return None
    path = _cache_path(url)
    if path.exists() and time.time() - path.stat().st_mtime < CACHE_DAYS * 86400:
        return path.read_bytes()
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=TIMEOUT,
                                     headers={"User-Agent": "Mozilla/5.0 (Sahaya form download)"}) as client:
            r = await client.get(url)
        if not kb.is_official_url(str(r.url)):
            logger.warning(f"Form link redirected away from a .gov.lk site: {r.url.host}")
            return None
        data = r.content
        if r.status_code != 200 or not data.startswith(b"%PDF") or len(data) > MAX_BYTES:
            logger.warning(f"Form download not usable: HTTP {r.status_code}, {len(data)} bytes, pdf={data[:4] == b'%PDF'}")
            return None
    except Exception as e:
        logger.warning("Form download failed ({})", type(e).__name__)
        return None
    CACHE_DIR.mkdir(exist_ok=True)
    kb.write_atomic(path, data)
    return data


def _file_name(form: dict) -> str:
    base = re.sub(r"[^A-Za-z0-9]+", "-", form.get("number") or form["name"]).strip("-")[:60] or "form"
    return f"{base}.pdf"


def _caption(form: dict, record: dict) -> str:
    title = form["name"] + (f" ({form['number']})" if form.get("number") else "")
    return (f"📄 {title}\n"
            f"Official link: {form['url']}\n"
            f"From: {record.get('source_title') or 'the official website'}")


async def send_forms(record_id: str, which: str, send_file: SendFile, send_text: SendText) -> dict:
    """Send the record's official form(s): the PDF file with the official link, or just the link if the download fails."""
    record, forms = forms_of(record_id)
    if record is None:
        return {"sent": False, "reason": NOT_FOUND_REASON}
    if not forms:
        return {"sent": False, "reason": "This service has no downloadable form on the official website. "
                                         "Tell the user the form is given at the office (see where_to_apply)."}
    picked = choose(forms, which)
    files, links = await asyncio.gather(*(fetch(f["url"]) for f in picked)), []
    sent = []
    for form, data in zip(picked, files):
        try:
            if data:
                await send_file(data, _file_name(form), _caption(form, record))
                sent.append(form["name"])
            else:
                await send_text(_caption(form, record) + "\n(I couldn't download the file just now — please use the "
                                                         "official link.)")
                links.append(form["name"])
        except Exception as e:
            logger.error("Sending form failed ({})", type(e).__name__)
            links.append(form["name"])
    logger.info(f"send_form({record_id}): {len(sent)} file(s), {len(links)} link-only")
    return {"sent": bool(sent or links), "sent_as_pdf": sent, "sent_as_link_only": links,
            "other_forms_available": [f["name"] for f in forms if f not in picked]}


if __name__ == "__main__":
    async def _demo(record_id: str):
        async def show_file(data: bytes, name: str, caption: str):
            print(f"[file] {name} ({len(data) // 1024} KB)\n{caption}\n")

        async def show_text(text: str):
            print(f"[text]\n{text}\n")

        print(await send_forms(record_id, " ".join(sys.argv[2:]), show_file, show_text))

    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(_demo(sys.argv[1] if len(sys.argv) > 1 else "nic_lost"))
