"""Shared tool contract for Sahaya (voice and chat use the same functions).

Service records come from the knowledge base (kb.py, kb/records.json): written from official government pages and
approved by a person before use. Drafts are labelled as "not yet checked by an officer".
"""

import asyncio
import math
import struct
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from loguru import logger
from pipecat.adapters.llm.schemas.direct_function import tool_options
from pipecat.frames.frames import OutputAudioRawFrame
from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.services.llm_service import FunctionCallParams

from . import forms
from . import kb
from .office import find_office

async def search_gov_kb(query: str, lang: str = "en") -> dict:
    """Find the Sri Lankan government service record (steps, documents, fees, where to apply, official source) for a
    question. Always call this before stating any requirement, document, fee or time. Shared by voice and chat.

    Args:
        query: The citizen's need in short English, e.g. "lost NIC replacement" or "damaged NIC". Use only the
            situation they actually said: never add one (lost, damaged, new, renewal, child) they didn't. If they
            only say there is a problem, keep it general ("NIC problem"); the result then offers options to ask about.
        lang: Language the citizen is using: "si" (Sinhala), "ta" (Tamil) or "en" (English).
    """
    return await kb.search(query, lang)


async def _search_gov_kb_handler(params: FunctionCallParams, ctx: "CallContext | None" = None):
    query = params.arguments.get("query", "")
    lang = params.arguments.get("lang", "en")
    result = await search_gov_kb(query, lang)
    logger.info("Knowledge lookup finished (found={})", result["found"])
    if ctx is not None and result.get("record_id"):
        ctx.remember("service", result["record_id"], result)  # remembered for "send the details to my chat"
    await params.result_callback(result)


search_gov_kb_schema = FunctionSchema(
    name="search_gov_kb",
    description=(
        "Look up the approved Sri Lankan government service record (steps, documents, office, source) "
        "for the caller's question. Always call this before stating any requirement."
    ),
    properties={
        "query": {
            "type": "string",
            "description": (
                "The caller's need in short English, e.g. 'lost NIC replacement'. Use only the situation the caller "
                "actually said: never add one (lost, damaged, new, renewal, child) they didn't. If they only say "
                "there is a problem, keep it general ('NIC problem'); the result then offers options to ask about."
            ),
        },
        "lang": {
            "type": "string",
            "enum": ["si", "ta", "en"],
            "description": "Language the caller is speaking: si=Sinhala, ta=Tamil, en=English.",
        },
    },
    required=["query", "lang"],
    handler=_search_gov_kb_handler,
)

def _checking_tone(rate: int = 24000) -> bytes:
    """A soft, short double beep (like a phone 'please hold' sound): 0.12 s tones, very low volume."""
    def beep(freq, secs):
        n = int(rate * secs)
        return [int(1800 * math.sin(2 * math.pi * freq * i / rate) * math.sin(math.pi * i / n)) for i in range(n)]
    samples = beep(660, 0.12) + [0] * int(rate * 0.08) + beep(880, 0.12)
    return struct.pack(f"<{len(samples)}h", *samples)


_TONE = _checking_tone()


async def _play_checking_tone(params: FunctionCallParams):
    """While the office search runs, play the soft tone every 1.5 s so the caller doesn't hear dead silence."""
    await asyncio.sleep(1.0)  # quick answers don't need it
    while True:
        await params.llm.push_frame(OutputAudioRawFrame(audio=_TONE, sample_rate=24000, num_channels=1))
        await asyncio.sleep(1.5)


@tool_options(cancel_on_interruption=False)  # runs in the background: Sahaya can keep talking while it searches
async def _find_office_handler(params: FunctionCallParams, ctx: "CallContext | None" = None):
    tone = asyncio.create_task(_play_checking_tone(params))
    try:
        result = await find_office(params.arguments.get("place", ""), params.arguments.get("lang", "en"))
    finally:
        tone.cancel()
    if ctx is not None and result.get("found"):
        ctx.remember("office", result["office"], result)  # remembered for "send the details to my chat"
    await params.result_callback(result)


find_office_schema = FunctionSchema(
    name="find_office",
    description=(
        "Find the Divisional Secretariat office responsible for any village, town or city in Sri Lanka, with its "
        "address, phone number, opening hours and web sources (live web search, takes a few seconds). Call it when "
        "the caller asks which office to go to, where their DS office is, or how to contact it. Ask for their "
        "village or town first if they have not said it."
    ),
    properties={
        "place": {
            "type": "string",
            "description": "The village, town or city where the caller lives, as they said it (any language).",
        },
        "lang": {
            "type": "string",
            "enum": ["si", "ta", "en"],
            "description": "Language the caller is speaking: si=Sinhala, ta=Tamil, en=English.",
        },
    },
    required=["place", "lang"],
    handler=_find_office_handler,
)

TOOLS = ToolsSchema(standard_tools=[search_gov_kb_schema, find_office_schema])


# ----------------------------------------------------------------------------------------------------------------------
# Per-call tools: remember what was found in this call, and (Telegram calls only) send it to the caller's chat.
# ----------------------------------------------------------------------------------------------------------------------
@dataclass
class CallContext:
    send: Callable[[str], Awaitable[None]] | None = None  # set only for channels that can message the caller
    send_file: Callable[[bytes, str, str], Awaitable[None]] | None = None  # (pdf, file name, caption) — official forms
    services: dict = field(default_factory=dict)          # record_id -> search_gov_kb result
    offices: dict = field(default_factory=dict)           # office name -> find_office result
    order: list = field(default_factory=list)             # ("service"|"office", key), most recent last

    def remember(self, kind: str, key: str, result: dict):
        (self.services if kind == "service" else self.offices)[key] = result
        if (kind, key) in self.order:
            self.order.remove((kind, key))
        self.order.append((kind, key))

    def pick(self, what: str) -> "CallContext":
        """Only the details the caller asked for: latest item, latest office, latest service, or everything."""
        if what == "all":
            items = list(self.order)
        else:
            kinds = {"office": ("office",), "service": ("service",)}.get(what, ("office", "service"))
            items = [next(((k, key) for k, key in reversed(self.order) if k in kinds), None)]
            items = [i for i in items if i]
        picked = CallContext()
        for kind, key in items:
            picked.remember(kind, key, (self.services if kind == "service" else self.offices)[key])
        return picked


DETAILS_HEADER = {
    "en": "📋 *Details from your call with Sahaya*",
    "si": "📋 *Sahaya සමඟ ඔබේ ඇමතුමේ විස්තර*",
    "ta": "📋 *Sahaya உடனான உங்கள் அழைப்பின் விவரங்கள்*",
}


def format_details(ctx: CallContext) -> str:
    """The chat message body, built ONLY from results found during the call (no AI-written facts)."""
    parts = []
    for kind, key in ctx.order:
        if kind == "office":
            parts.append(_office_block(ctx.offices[key]))
            continue
        s = ctx.services[key]
        lines = [f"*{s['service']}*"]
        lines += [f"{i}. {step}" for i, step in enumerate(s.get("steps", []), 1)]
        if s.get("documents"):
            lines.append("Documents:")
            lines += [f"• {d}" for d in s["documents"]]
        for label, key in (("Fees", "fees"), ("Where to apply", "where_to_apply"), ("Time", "processing_time")):
            if s.get(key):
                lines.append(f"{label}: {s[key]}")
        for f in s.get("forms") or []:
            lines.append(f"📄 Form: {f['name']} — {f['url']}")
        lines.append(f"Source: {s.get('source_title') or 'official website'} — {s.get('source_url') or ''}".rstrip(" —"))
        if s.get("status") == "approved":
            lines.append("✅ Approved by Sahaya officer")
        else:
            lines.append("From the official website; not yet checked by an officer.")
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def _office_block(o: dict) -> str:
    lines = [f"*{o['office']}*" + (f" ({o['district']} district)" if o.get("district") else "")]
    for icon, key in (("📍", "address"), ("📞", "phone"), ("🕘", "hours"), ("🗺️", "map_link")):
        if o.get(key):
            lines.append(f"{icon} {o[key]}")
    lines.append(f"Source: {o.get('source_summary')}")
    lines.append(o.get("note") or "Please call the office to confirm before you travel.")
    return "\n".join(lines)


_background: set[asyncio.Task] = set()


async def _deliver(ctx: CallContext, body: str, lang: str):
    """Translate (Sinhala/Tamil) and send. A failed or messy translation falls back to the English text."""
    text, used = body, "en"
    if lang in ("si", "ta"):
        from .chat import translate  # local import: chat imports this module
        translated = await translate(body, lang)
        if translated:
            text, used = translated, lang
    header = DETAILS_HEADER[used]  # fixed header, never machine-translated
    try:
        await ctx.send(header + "\n\n" + text)
        logger.info(f"send_to_chat: sent {len(ctx.services)} service(s), {len(ctx.offices)} office(s) in {used}")
    except Exception as e:
        logger.error("Could not send details to chat ({})", type(e).__name__)


async def _send_to_chat_handler(params: FunctionCallParams, ctx: CallContext):
    lang = params.arguments.get("lang", "en")
    what = params.arguments.get("what", "latest")
    picked = ctx.pick(what)  # only what the caller asked for — not the whole call
    if not picked.order:
        reason = ("Nothing has been found in this call yet, so there is nothing to send." if not ctx.order
                  else f"No {what} details were found in this call yet.")
        result = {"sent": False, "reason": reason}
    else:
        picked.send = ctx.send
        sending = [f"{k}: {key}" for k, key in picked.order]
        if lang == "en":
            await _deliver(picked, format_details(picked), "en")
            result = {"sent": True, "sent_items": sending}
        else:
            # Translation takes ~10 s: send in the background so the caller isn't left waiting in silence.
            task = asyncio.create_task(_deliver(picked, format_details(picked), lang))
            _background.add(task)
            task.add_done_callback(_background.discard)
            result = {"sent": True, "sent_items": sending,
                      "note": "The message is on its way and will arrive in the chat in a few seconds."}
    await params.result_callback(result)


def _copy(schema: FunctionSchema, handler) -> FunctionSchema:
    return FunctionSchema(name=schema.name, description=schema.description, properties=schema.properties,
                          required=schema.required, handler=handler)


def make_tools(ctx: CallContext) -> ToolsSchema:
    """Tools for one call. send_to_chat is only offered when the call can message the caller (Telegram)."""
    async def kb(params):
        await _search_gov_kb_handler(params, ctx)

    @tool_options(cancel_on_interruption=False)
    async def office(params):
        await _find_office_handler(params, ctx)

    tools = [_copy(search_gov_kb_schema, kb), _copy(find_office_schema, office)]
    if ctx.send is not None:
        async def send(params):
            await _send_to_chat_handler(params, ctx)

        tools.append(FunctionSchema(
            name="send_to_chat",
            description=(
                "Send ONLY the details the caller asks for as a message to their chat. Call it when the caller asks to "
                "send, text or message something to their chat. Choose 'what' from the caller's words."
            ),
            properties={
                "what": {
                    "type": "string",
                    "enum": ["latest", "office", "service", "all"],
                    "description": (
                        "office = office address/phone/hours/location; service = the steps/documents/checklist; "
                        "all = only if they ask for everything / all the details; latest = they just say "
                        "'send the details' or 'send that' (the last thing discussed)."
                    ),
                },
                "lang": {"type": "string", "enum": ["si", "ta", "en"],
                         "description": "Language the caller is speaking: si=Sinhala, ta=Tamil, en=English."},
            },
            required=["what", "lang"],
            handler=send,
        ))
    if ctx.send is not None and ctx.send_file is not None:
        async def form(params):
            await _send_form_handler(params, ctx)

        tools.append(FunctionSchema(
            name="send_form",
            description=(
                "Send the official application form (PDF from the government website, with its official link) to the "
                "caller's chat. You CAN send files to their chat. Call it when the caller asks for the form, a copy of "
                "the form, or to send the form to their chat. Leave record_id empty for the service last discussed."
            ),
            properties={
                "record_id": {"type": "string",
                              "description": "record_id from search_gov_kb. Leave empty for the last service discussed."},
                "which": {"type": "string",
                          "description": "Which form, if the caller named one (e.g. 'translation'). Empty = all."},
            },
            required=[],
            handler=form,
        ))
    return ToolsSchema(standard_tools=tools)


async def _send_form_handler(params: FunctionCallParams, ctx: CallContext):
    # A missing or slightly wrong record_id falls back to the service last discussed in this call.
    last = next((key for kind, key in reversed(ctx.order) if kind == "service"), "")
    record_id = forms.resolve(params.arguments.get("record_id", ""), last)
    record, available = forms.forms_of(record_id)
    if record is None:
        result = {"sent": False, "reason": forms.NOT_FOUND_REASON}
    elif not available:
        result = {"sent": False, "reason": "This service has no downloadable form on the official website; the form "
                                           "is given at the office."}
    else:
        picked = forms.choose(available, params.arguments.get("which", ""))
        # Downloading takes a few seconds: send in the background so the caller isn't left in silence.
        task = asyncio.create_task(forms.send_forms(record_id, params.arguments.get("which", ""), ctx.send_file, ctx.send))
        _background.add(task)
        task.add_done_callback(_background.discard)
        result = {"sending": [f["name"] for f in picked],
                  "note": "The form is on its way to the caller's chat (PDF with the official link) and will arrive "
                          "in a few seconds."}
    await params.result_callback(result)
