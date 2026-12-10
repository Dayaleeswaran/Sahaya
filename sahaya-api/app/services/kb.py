"""Sahaya knowledge base: officer-approved service records + meaning-based search (Gemini embeddings).

Records live in kb/records.json. Each starts as "draft" (written from an official web page) and becomes "approved"
once a person checks it against the source:

    python kb.py list
    python kb.py approve nic_damaged
    python kb.py search "my ID card got wet"

Search embeds the question and compares it with each record (cached in kb/index.json, recomputed only when a record
changes). If two records are close (lost vs damaged NIC), both come back as options so Sahaya can ask which applies.
"""

import argparse
import asyncio
import datetime
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from loguru import logger

from app.settings import API_DIR

KB_DIR = API_DIR / "data" / "kb"
RECORDS_FILE = KB_DIR / "records.json"
INDEX_FILE = KB_DIR / "index.json"
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-2")
MIN_SCORE = float(os.getenv("KB_MIN_SCORE", "0.55"))   # below this: no matching record (0.68 rejected real spoken questions, e.g. 0.63)
TIE_MARGIN = float(os.getenv("KB_TIE_MARGIN", "0.03"))  # top two within this: ask which one applies
APPROVER = "Sahaya officer"  # approvals never show a person's name
REQUIRED = ("id", "service", "applies_when", "steps", "documents", "status")
PUBLIC_FIELDS = ("service", "applies_when", "steps", "documents", "fees", "where_to_apply", "processing_time",
                 "office", "forms", "source_title", "source_url", "status")

_records: list[dict] | None = None
_records_version: tuple[int, int, int, int] | None = None
_index: dict | None = None


# ---------------------------------------------------------------------------------------------- records
def load_records() -> list[dict]:
    global _records, _records_version
    with RECORDS_FILE.open(encoding="utf-8") as file:
        stat = os.fstat(file.fileno())
        version = (stat.st_dev, stat.st_ino, stat.st_mtime_ns, stat.st_size)
        if _records is not None and _records_version == version:
            return _records
        records = json.load(file)
    ids = {r.get("id") for r in records}
    for r in records:
        validate_record(r, ids)
    _records, _records_version = records, version
    return records


STATUSES = ("draft", "approved", "needs_source")
# Fields citizens read (in replies and the web panel): internal record ids like "nic_lost" must never appear in them.
CITIZEN_TEXT = ("service", "applies_when", "steps", "documents", "fees", "where_to_apply", "processing_time", "office")


def validate_record(r: dict, record_ids=()):
    """The rules every record must meet (used when loading the file and when an officer saves a record).
    record_ids: all record ids, so a cross-reference like "see nic_lost" in citizen-facing text is rejected."""
    missing = [f for f in REQUIRED if f not in r]
    if missing:
        raise ValueError(f"Record {r.get('id')!r} is missing {missing}")
    if r["status"] not in STATUSES:
        raise ValueError(f"Record {r['id']!r} has an unknown status {r['status']!r}")
    if r["status"] in ("draft", "approved") and not r.get("source_url"):
        raise ValueError(f"Record {r['id']!r} has no source_url")
    for f in r.get("forms") or []:
        if not f.get("name") or not is_official_url(f.get("url", "")):
            raise ValueError(f"Record {r['id']!r}: form {f.get('name')!r} needs a name and an official "
                             f"https://….gov.lk link, got {f.get('url')!r}")
    if record_ids:
        texts = [r.get(f) for f in CITIZEN_TEXT]
        text = "\n".join(t if isinstance(t, str) else "\n".join(map(str, t)) for t in texts if t)
        leaked = sorted(i for i in record_ids if i and re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", text))
        if leaked:
            raise ValueError(f"Record {r['id']!r} shows the internal id {leaked[0]!r} to citizens; "
                             f"name the service in words instead")


def is_official_url(url: str) -> bool:
    """Only Sri Lankan government websites (https, *.gov.lk) — forms are never sent from anywhere else."""
    p = urlparse(url)
    host = (p.hostname or "").lower()
    return p.scheme == "https" and (host == "gov.lk" or host.endswith(".gov.lk"))


def get_record(record_id: str) -> dict | None:
    return next((r for r in load_records() if r["id"] == record_id), None)


def write_atomic(path: Path, data: bytes) -> None:
    """Publish complete files to other processes sharing the knowledge volume."""
    file = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(file.name)
    try:
        with file:
            file.write(data)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def save_records(records: list[dict]):
    global _records
    data = json.dumps(records, ensure_ascii=False, indent=2) + "\n"
    write_atomic(RECORDS_FILE, data.encode("utf-8"))
    _records = None


def usable(record: dict) -> bool:
    """Approved records always; drafts only while KB_ALLOW_DRAFTS is true (demo period)."""
    if record["status"] == "approved":
        return True
    return record["status"] == "draft" and os.getenv("KB_ALLOW_DRAFTS", "true").lower() == "true"


def _search_text(r: dict) -> str:
    return "\n".join([r["service"], r["applies_when"], *r.get("keywords", []), *r["steps"], *r["documents"]])


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------------------------- embeddings
def _client():
    from .chat import _get_client  # same Vertex / AI Studio setup as the chat agent
    return _get_client()


async def _embed_one(text: str) -> list[float]:
    response = await asyncio.wait_for(
        _client().aio.models.embed_content(model=EMBED_MODEL, contents=text),
        timeout=float(os.getenv("EMBED_TIMEOUT", "15")),
    )
    return response.embeddings[0].values


async def _embed(texts: list[str]) -> list[list[float]]:
    # One request per text: gemini-embedding-2 treats a list of contents as ONE combined input (one vector).
    return list(await asyncio.gather(*(_embed_one(t) for t in texts)))


async def _ensure_index(records: list[dict]) -> dict:
    """{record id: {"hash": ..., "vector": [...]}}; only new or changed records are embedded."""
    global _index
    if _index is None:
        _index = json.loads(INDEX_FILE.read_text(encoding="utf-8")) if INDEX_FILE.exists() else {}
    index = dict(_index)
    stale = [r for r in records if index.get(r["id"], {}).get("hash") != _hash(_search_text(r))]
    gone = set(index) - {r["id"] for r in records}
    if stale or gone:
        vectors = await _embed([_search_text(r) for r in stale])
        for r, v in zip(stale, vectors):
            index[r["id"]] = {"hash": _hash(_search_text(r)), "vector": v}
        for record_id in gone:
            index.pop(record_id)
        write_atomic(INDEX_FILE, json.dumps(index).encode("utf-8"))
        _index = index
        logger.info(f"Knowledge base index updated for {[r['id'] for r in stale]}")
    return index


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1.0)


def _keyword_scores(query: str) -> list[tuple[float, dict]]:
    q = query.lower()
    return [(sum(k.lower() in q for k in r.get("keywords", [])) / 10, r) for r in load_records()]


# ---------------------------------------------------------------------------------------------- search
def _public(r: dict) -> dict:
    out = {"record_id": r["id"], **{k: r.get(k) for k in PUBLIC_FIELDS}}
    if r["status"] == "approved":
        out["approval"] = f"Approved by {APPROVER}"
    if r["status"] == "draft":
        # Part of the source label itself, so it survives rewording and translation of the answer.
        out["source_title"] = f"{r.get('source_title')} (official website; not yet checked by an officer)"
        out["verification"] = ("Taken from the official website shown in source_url, but not yet checked by an "
                               "officer. Say so when you use it.")
    return out


def _topic(r: dict) -> str:
    """What the record is about: the first part of its id (nic_lost -> nic, driving_licence_new -> driving)."""
    return r.get("topic") or r["id"].split("_")[0]


async def search(query: str, lang: str = "en") -> dict:
    """Best matching record, two options to choose between, or not found."""
    try:
        records = load_records()
        index = await _ensure_index(records)
        qv = (await _embed([query]))[0]
        scored = sorted(((_cosine(qv, index[r["id"]]["vector"]), r) for r in records),
                        key=lambda x: x[0], reverse=True)
        method, min_score = "meaning", MIN_SCORE
    except Exception as e:
        logger.warning("Embedding search unavailable ({}); using keywords", type(e).__name__)
        scored = sorted(_keyword_scores(query), key=lambda x: x[0], reverse=True)
        method, min_score = "keywords", 0.1

    best_score, best = scored[0]
    logger.info(f"kb.search({method}) -> {best['id']} ({best_score:.2f})"
                + (f", next {scored[1][1]['id']} ({scored[1][0]:.2f})" if len(scored) > 1 else ""))
    if best_score < min_score:
        return {"found": False, "source": None,
                "message": ("No approved record for this question. Refer the caller to their Divisional Secretariat. "
                            "Do not add a Source line or any link.")}

    if best["status"] == "needs_source" or not usable(best):
        return {"found": False, "service": best["service"], "where_to_apply": best.get("where_to_apply"), "source": None,
                "message": ("There is no officer-approved record for this service yet. Do not give steps, documents "
                            "or fees, and do not add a Source line or any link. Suggest asking at the Divisional "
                            "Secretariat.")}

    if len(scored) > 1:
        second_score, second = scored[1]
        # Ask "which one?" only between situations of the same thing (lost vs damaged NIC, new vs lost passport) —
        # never between unrelated services that merely share a word like "renew".
        same_topic = _topic(best) == _topic(second)
        if (same_topic and best_score - second_score < TIE_MARGIN and usable(second)
                and second["status"] != "needs_source"):
            return {"found": True, "options": [
                {"record_id": r["id"], "service": r["service"], "applies_when": r["applies_when"]} for r in (best, second)
            ], "message": "Two services could match. Ask the caller ONE short question to choose, then search again."}

    return {"found": True, **_public(best)}


# ---------------------------------------------------------------------------------------------- CLI
def _cli():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Sahaya knowledge base")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    ap = sub.add_parser("approve")
    ap.add_argument("record_id")
    sp = sub.add_parser("search")
    sp.add_argument("query", nargs="+")
    args = parser.parse_args()

    records = load_records()
    if args.cmd == "list":
        for r in records:
            print(f"{r['id']:24} {r['status']:13} {r.get('verified_by') or '-':16} {r.get('source_url') or '(no source)'}")
    elif args.cmd == "approve":
        r = next((r for r in records if r["id"] == args.record_id), None)
        if not r:
            sys.exit(f"No record {args.record_id!r}")
        if r["status"] == "needs_source":
            sys.exit("This record has no official source yet; add the steps and source_url first.")
        r.update(status="approved", verified_by=APPROVER, verified_on=datetime.date.today().isoformat())
        save_records(records)
        print(f"Approved {r['id']} ({APPROVER})")
    elif args.cmd == "search":
        print(json.dumps(asyncio.run(search(" ".join(args.query))), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    _cli()
