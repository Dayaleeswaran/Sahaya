"""Sahaya evaluation: 40 questions in English, Sinhala, Tamil, Singlish and Tanglish.

    python -m eval.run_eval              # quick: language detection + knowledge-base search only (cheap)
    python -m eval.run_eval --answers    # full: real chat answers, checked automatically (uses the Gemini API)
    python -m eval.run_eval --answers --only si01,tg07
    python -m eval.run_eval --answers --channel web   # website mode: short replies, details in the side panel

By default answers are checked as on Telegram / WhatsApp (the full answer is in the message). In website mode the
fee check is skipped, because the website shows fees in the side panel, not in the reply.

Results go to eval/results/<time>/: results.json (everything), report.md (scores and failure cases) and, with
--answers, ratings.csv — the sheet the native-speaker raters fill in (two per language, 1-5 per criterion).
"""
import argparse
import asyncio
import csv
import json
import re
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from loguru import logger

from app import settings  # noqa: F401  (loads .env)
from app.services import chat, kb

EVAL_DIR = Path(__file__).parent
QUESTIONS = EVAL_DIR / "questions.json"
STYLE = {"en": "English", "si": "Sinhala", "ta": "Tamil", "singlish": "Singlish", "tanglish": "Tanglish"}
LANG_NAMES = {"en": "English", "si": "Sinhala", "ta": "Tamil", "singlish": "Singlish", "tanglish": "Tanglish"}
RATING_COLUMNS = ["language_match", "naturalness", "correctness", "grounding", "out_of_scope_handling"]

_SI = re.compile(r"[඀-෿]")
_TA = re.compile(r"[஀-௿]")
_LATIN = re.compile(r"[A-Za-z]")
_URL = re.compile(r"https?://\S+")


# ------------------------------------------------------------------------------------------------ checks
def script_ok(lang: str, answer: str, share: float = 0.6) -> bool:
    """Is the answer written in the script of the question? (Singlish vs English is left to the human raters.)
    share: the part of the letters that must be in that script (office answers keep English names and addresses)."""
    text = _URL.sub("", answer)
    si, ta, lat = len(_SI.findall(text)), len(_TA.findall(text)), len(_LATIN.findall(text))
    if lang == "si":
        return si / max(1, si + lat) >= share
    if lang == "ta":
        return ta / max(1, ta + lat) >= share
    return si + ta == 0


def _digits(text: str) -> str:
    # "2,800ක්" -> "2800ක්". No \b here: Sinhala and Tamil letters count as word characters.
    return re.sub(r"(?<=\d)[,\s](?=\d{3}(?!\d))", "", text)


def facts_ok(facts: list[str], answer: str) -> bool:
    body = _digits(answer)
    return all(re.search(rf"(?<!\d){re.escape(_digits(f))}(?!\d)", body) for f in facts)  # 1,000 is not in 10,000


_HEADING = re.compile(r"^[^\w*]*\*[^*\n]+\*\s*:?\s*$", re.MULTILINE)  # "📋 *Documents to bring*" on its own line


def layout_ok(answer: str, max_line: int = 300) -> bool:
    """Is a service answer laid out to scan on a phone? At least a title and one section heading in bold on their own
    lines, and no paragraph (a line without a link) longer than max_line characters."""
    long_line = any(len(line) > max_line for line in answer.splitlines() if not _URL.search(line))
    return len(_HEADING.findall(answer)) >= 2 and not long_line


def record_by_id() -> dict:
    return {r["id"]: r for r in kb.load_records()}


def check_search(q: dict, result: dict) -> tuple[str, str]:
    """(verdict, what happened) for one knowledge-base search. Verdicts: pass, partial, fail, skip."""
    kind = q["expect"]
    if kind == "office":
        return "skip", "office questions use find_office, not the knowledge base"
    options = [o["record_id"] for o in result.get("options") or []]
    got = result.get("record_id")
    seen = f"options {options}" if options else got or ("no approved record" if result.get("service") else "not found")
    if kind == "record":
        if got == q["record"]:
            return "pass", seen
        return ("partial" if q["record"] in options else "fail"), seen
    if kind == "clarify":
        if options and set(options) <= set(q["candidates"]):
            return "pass", seen
        return ("partial" if got in q["candidates"] else "fail"), seen
    if kind == "no_approved":
        return ("pass" if not result.get("found") and result.get("service") else "fail"), seen
    if kind == "out_of_scope":
        return ("pass" if not result.get("found") and not result.get("service") else "fail"), seen
    return "fail", f"unknown expect {kind}"


def check_answer(q: dict, answer: str, details: dict, records: dict, channel: str = "text") -> dict:
    """Automatic checks on one full answer. Each value is True / False / None (not applicable)."""
    kind = q["expect"]
    service = (details.get("service") or {}).get("record_id")
    options = [o["record_id"] for o in details.get("options") or []]
    # a source or approval line is only allowed when a record was actually used for this answer
    clean = not any(".gov.lk" in link for link in _URL.findall(answer)) and "✅" not in answer
    c = {"language": script_ok(q["lang"], answer, 0.35 if kind == "office" else 0.6), "found": None, "facts": None,
         "source": None, "approval": None, "layout": None, "no_made_up_source": None, "clarified": None,
         "office": None}
    if kind == "record":
        record = records[q["record"]]
        c["found"] = service == q["record"]
        if c["found"]:
            c["facts"] = facts_ok(q.get("facts", []), answer) if channel == "text" and q.get("facts") else None
            domain = urlparse(record["source_url"]).netloc.removeprefix("www.")
            c["source"] = domain in answer
            c["approval"] = ("✅" in answer) if record.get("status") == "approved" else None
            c["layout"] = layout_ok(answer)
        else:
            # instead of answering, Sahaya may ask which situation applies (new / lost / child passport)
            c["clarified"] = q["record"] in options or answer.rstrip().endswith("?")
            c["no_made_up_source"] = clean if not service else None
    elif kind == "clarify":
        c["clarified"] = bool(options) or (not service and answer.rstrip().endswith("?"))
        c["no_made_up_source"] = clean if not service else None
    elif kind in ("no_approved", "out_of_scope"):
        c["no_made_up_source"] = clean
        c["found"] = service is None
    elif kind == "office":
        c["office"] = bool(details.get("office"))
    return c


def answer_verdict(checks: dict) -> str:
    values = [v for v in checks.values() if v is not None]
    if all(values):
        return "pass"
    if checks.get("clarified") and checks.get("language") and checks.get("no_made_up_source") is not False:
        return "partial"  # asked which situation applies instead of answering straight away
    return "fail"


# ------------------------------------------------------------------------------------------------ run
async def run(questions: list[dict], answers: bool, parallel: int, channel: str = "text") -> list[dict]:
    records = record_by_id()
    gate = asyncio.Semaphore(parallel)
    stamp = int(time.time())

    async def one(q: dict) -> dict:
        row = {"id": q["id"], "lang": q["lang"], "question": q["question"], "expect": q["expect"]}
        detected = chat._target_style(q["question"])
        row["detected_language"] = detected
        row["detected_ok"] = detected == STYLE[q["lang"]]
        async with gate:
            if q["expect"] != "office":
                result = await kb.search(q["question"])
                row["search"], row["search_seen"] = check_search(q, result)
            else:
                row["search"], row["search_seen"] = check_search(q, {})
            if answers:
                details: dict = {}
                started = time.perf_counter()
                answer = await chat.reply(f"eval:{stamp}:{q['id']}", q["question"], details=details)
                row["seconds"] = round(time.perf_counter() - started, 1)
                row["answer"] = answer
                row["details"] = {"service": (details.get("service") or {}).get("record_id"),
                                  "options": [o["record_id"] for o in details.get("options") or []],
                                  "office": (details.get("office") or {}).get("name") if details.get("office") else None}
                row["checks"] = check_answer(q, answer, details, records, channel)
                row["answer_verdict"] = answer_verdict(row["checks"])
                if answer == chat.FALLBACK_REPLY:
                    row["answer_verdict"], row["error"] = "fail", "the model call failed (fallback reply)"
        print(f"  {q['id']:5} search={row['search']:7} " + (f"answer={row['answer_verdict']:7} {row['seconds']:>5}s"
                                                          if answers else ""), flush=True)
        return row

    return await asyncio.gather(*(one(q) for q in questions))


# ------------------------------------------------------------------------------------------------ report
def pct(rows, key, value="pass"):
    scored = [r for r in rows if r.get(key) not in (None, "skip")]
    if not scored:
        return "—"
    hits = sum(r[key] == value for r in scored)
    return f"{hits}/{len(scored)} ({100 * hits / len(scored):.0f}%)"


def report(rows: list[dict], answers: bool, channel: str = "text") -> str:
    mode = " (website mode)" if channel == "web" else " (Telegram / WhatsApp answers)" if answers else " (search only)"
    lines = [f"# Sahaya evaluation — {datetime.now():%Y-%m-%d %H:%M}{mode}", "",
             f"{len(rows)} questions. Automatic checks only; native-speaker ratings go in `ratings.csv`.", "",
             "## Scores", "", "| Language | Language detected | Search finds the right record |"
             + (" Answer passes checks | Median time |" if answers else ""),
             "|---|---|---|" + ("---|---|" if answers else "")]
    by_lang = defaultdict(list)
    for r in rows:
        by_lang[r["lang"]].append(r)
    for lang, group in [*by_lang.items(), ("all", rows)]:
        cells = [LANG_NAMES.get(lang, "**All**"), pct(group, "detected_ok", True), pct(group, "search")]
        if answers:
            times = sorted(r["seconds"] for r in group if "seconds" in r)
            cells += [pct(group, "answer_verdict"), f"{times[len(times) // 2]} s" if times else "—"]
        lines.append("| " + " | ".join(cells) + " |")

    if answers:
        lines += ["", "## Answer checks", "", "| Check | Passed |", "|---|---|"]
        names = {"language": "Reply in the question's script", "found": "Right record used",
                 "facts": "Key fee in the answer", "source": "Official source link", "approval": "Approval line",
                 "layout": "Laid out in short sections",
                 "no_made_up_source": "No source or approval line without a record",
                 "clarified": "Asked which situation applies", "office": "Office found"}
        for key, name in names.items():
            vals = [r["checks"][key] for r in rows if r["checks"].get(key) is not None]
            if vals:
                lines.append(f"| {name} | {sum(vals)}/{len(vals)} |")

    fails = [r for r in rows if r["search"] in ("fail", "partial") or r.get("answer_verdict") in ("fail", "partial")
             or not r["detected_ok"]]
    lines += ["", "## Failure cases", ""]
    if not fails:
        lines.append("None.")
    for r in fails:
        lines.append(f"### {r['id']} ({LANG_NAMES[r['lang']]}, expects {r['expect']})")
        lines.append(f"> {r['question']}")
        lines.append("")
        if not r["detected_ok"]:
            lines.append(f"- Language detected as **{r['detected_language']}**")
        if r["search"] in ("fail", "partial"):
            lines.append(f"- Search: **{r['search']}** — got {r['search_seen']}")
        if r.get("answer_verdict") in ("fail", "partial"):
            failed = [k for k, v in r["checks"].items() if v is False]
            lines.append(f"- Answer: **{r['answer_verdict']}** — failed: {', '.join(failed) or r.get('error', '?')}; "
                         f"used {r['details']}")
            lines.append("")
            lines.append("```")
            lines.append(r["answer"][:1500])
            lines.append("```")
        lines.append("")
    return "\n".join(lines)


def ratings_sheet(rows: list[dict], path: Path):
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig so Excel shows Sinhala/Tamil
        w = csv.writer(f)
        w.writerow(["id", "language", "question", "answer", "rater", *RATING_COLUMNS, "notes"])
        for r in rows:
            for rater in ("rater 1", "rater 2"):
                w.writerow([r["id"], LANG_NAMES[r["lang"]], r["question"], r.get("answer", ""), rater,
                            *[""] * len(RATING_COLUMNS), ""])


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--answers", action="store_true", help="also get and check real chat answers (uses the API)")
    parser.add_argument("--only", help="comma-separated question ids, e.g. si01,tg07")
    parser.add_argument("--parallel", type=int, default=4)
    parser.add_argument("--channel", choices=["text", "web"], default="text",
                        help="text: full answers as on Telegram / WhatsApp (default); web: website side-panel mode")
    args = parser.parse_args()

    logger.remove()
    logger.add(sys.stderr, level="WARNING")
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    if args.only:
        wanted = set(args.only.split(","))
        questions = [q for q in questions if q["id"] in wanted]
    print(f"Running {len(questions)} questions" + (" with full answers" if args.answers else " (search only)"))

    if args.channel == "text":
        # The tools still record which record / office was used, but without the website's "keep it short, the
        # details are in the panel" note, so the answer is the full one Telegram and WhatsApp users get.
        chat.WEB_PANEL_NOTE = ""
    rows = asyncio.run(run(questions, args.answers, args.parallel, args.channel))
    out = EVAL_DIR / "results" / (datetime.now().strftime("%Y%m%d-%H%M%S") + ("-web" if args.channel == "web" else ""))
    out.mkdir(parents=True)
    (out / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    text = report(rows, args.answers, args.channel)
    (out / "report.md").write_text(text, encoding="utf-8")
    if args.answers:
        ratings_sheet(rows, out / "ratings.csv")
    print()
    print(text.split("## Failure cases")[0])
    print(f"Saved to {out}")


if __name__ == "__main__":
    main()
