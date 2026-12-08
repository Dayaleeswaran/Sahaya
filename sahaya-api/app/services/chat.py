"""Shared Sahaya text chat, grounded in the same knowledge base as voice calls.

Local test:  python -m app.services.chat "mage NIC eka nathi una, mokada karanna one?"
"""

import asyncio
import functools
import logging
import os
import re
import sys
import unicodedata
from collections import defaultdict, deque

from google import genai
from google.genai import types
from loguru import logger

from .office import find_office
from .prompt import CHAT_INSTRUCTION
from .tools import search_gov_kb

# We keep our own per-user history, so the SDK's "use Chat for AFC" advice doesn't apply.
logging.getLogger("google_genai.models").setLevel(logging.ERROR)

MAX_TURNS = 10  # remembered user+assistant pairs per WhatsApp user
FALLBACK_REPLY = (
    "Sorry, I couldn't answer just now. Please try again in a minute, or contact your Divisional Secretariat."
)

_client: genai.Client | None = None
_history: dict[str, deque] = defaultdict(lambda: deque(maxlen=MAX_TURNS * 2))


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        if os.getenv("USE_VERTEX", "true").lower() == "true":
            _client = genai.Client(
                vertexai=True,
                project=os.environ["GOOGLE_CLOUD_PROJECT"],
                location=os.getenv("CHAT_LOCATION", "global"),
            )
        else:
            _client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    return _client


def _whatsapp_format(text: str) -> str:
    """Turn Markdown into WhatsApp style: **bold** -> *bold*, headings -> bold lines, '* item' -> '• item'."""
    text = re.sub(r"\*\*(.+?)\*\*", r"*\1*", text)
    text = re.sub(r"^#{1,6}\s*(.+)$", r"*\1*", text, flags=re.MULTILINE)
    text = re.sub(r"^[ \t]*[*-][ \t]+", "• ", text, flags=re.MULTILINE)  # [ \t], not \s: keep the blank line above
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^(?:•|\d{1,2}\.) .{220,}$", _split_bullet, text, flags=re.MULTILINE)
    # a blank line before "Source: <title> — <url>", so it doesn't run into the form list above it
    text = re.sub(r"(?<=\S)\n(?=[^\n]*\S[ \t]+[—–][ \t]+https?://\S+[ \t]*$)", "\n\n", text, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# A sentence end inside a bullet: ". " + a capital or non-Latin letter, but not after "Rs.", "No.", "e.g." etc.
_SENTENCE_END = re.compile(r"(?<!\bRs)(?<!\bNo)(?<!\bnos)(?<!\bDr)(?<!\bMr)(?<!\bMrs)(?<!\bSt)(?<!\be\.g)(?<!\bi\.e)"
                           r"(?<!\betc)(?<!\bvs)(?<=[^\s.]\.)\s+(?=[^\W\da-z_])")


def _split_bullet(m: re.Match) -> str:
    """Record fields are often one long paragraph ("Through your officer… One Day Service: Head Office…"). A long bullet
    is split at its sentence ends into one bullet per sentence, so it can be read on a phone; a long numbered step keeps
    its number and goes on, indented, on the next lines. No word is changed."""
    marker, body = m[0].split(" ", 1)
    return f"{marker} " + ("\n• " if marker == "•" else "\n    ").join(_SENTENCE_END.split(body))


_SOURCE_LINE = re.compile(r"^(?P<head>[^\n]*?\S)\s+[—–-]\s+(?P<url>https?://\S+)\s*$", re.MULTILINE)
_NAMED_LINK = re.compile(r"^(?P<lead>[ \t]*(?:[•📄🔗][ \t]*)?)(?P<name>[^\n:]*[^\s:]):[ \t]+(?P<url>https?://\S+)\s*$",
                         re.MULTILINE)


def _link(label: str, url: str) -> str:
    # ( ) ] would end the Markdown link early (e.g. ".../3.6.1(a)Incorporation.pdf"), so encode them.
    url = url.rstrip(".,;").replace("(", "%28").replace(")", "%29").replace("]", "%5D")
    return f"[{label.replace('[', '').replace(']', '').strip()}]({url})"


def linked(text: str) -> str:
    """For chats that show [label](url) links (Telegram, the website): turn the long raw URLs of an answer into short
    labelled links. "Source: DRP — https://…" -> "Source: [DRP](https://…)", "• Application form: https://…" ->
    "• [Application form](https://…)". Lines with a bare URL (e.g. a map link) are left as they are."""
    def source(m: re.Match) -> str:
        head = m["head"]
        word, colon, title = head.partition(": ")
        return f"{word}: {_link(title, m['url'])}" if colon and title.strip() else _link(head, m["url"])

    text = _SOURCE_LINE.sub(source, text)
    return _NAMED_LINK.sub(lambda m: m["lead"] + _link(m["name"], m["url"]), text)


STYLE_PROMPT = """\
You fix the language of an assistant's chat reply. You never answer the user yourself.

Target language: {target}
({target_note})

Output the ASSISTANT REPLY below in the target language, with the same meaning. If it is already in the target
language, output it unchanged. Translate every sentence, step, document name and note. Keep office names, place
names, "NIC", every number (fees, phone numbers, dates, times), link markers like [[L1]], emoji, source names
(e.g. "Google Maps") and the layout exactly: the same lines and blank lines, emoji, *bold* headings, numbered and •
lists (translate the heading words, keep their emoji and *bold*). Do not add or remove any facts.
Output only the rewritten reply.

ASSISTANT REPLY:
{reply}"""

_TARGET_NOTES = {
    "English": "plain, simple English",
    "Singlish": "Sinhala words written in English letters, e.g. \"Oyage NIC eka nathi unama karanna one deval:\" "
                "(in Singlish \"mama\" means \"I\"). Use only English letters for every word — no Sinhala script",
    "Tanglish": "Tamil words written in English letters, e.g. \"Ungal NIC tholainjiruchu na, neenga seiya vendiyathu:\" "
                "Use only English letters for every word — no Tamil script (write \"nirappunga\", not \"நிரப்புங்கள்\")",
    "Sinhala": "Sinhala script (සිංහල)",
    "Tamil": "Tamil script (தமிழ்)",
}

_SI = re.compile(r"[඀-෿]")
_TA = re.compile(r"[஀-௿]")

# Common Sinhala / Tamil words people type in English letters. A message with none of them is treated as English.
_SINGLISH = set("""eka ekak ekata ekka mage mata mama oya oyage oyata oyala api apita mokada mokakda monawada kohomada
koheda kohenda kiyada kiyanna karanna karanne karapu karala nathi naththe naha una wuna unama giya wela wenna
puluwanda puluwan puluwand denna dennako ganna gannako yanna evanna ewanna ewanawada thiyenawa tiyenawa thiyanawa
thiyenne tiyenne gana ganna oneda onida ona oni ane aney hari harida neda nedda ithin dan ada heta wage nisa
walata wala ge gihin aran kiyala balanna danna dannawa widiyata wisthara wistara thawa thawath tawa kiyannako
ahanna yawanna yawannako mokak monawa kawda koheda lassanata hodata poddak tikak godak""".split())
_TANGLISH = set("""en enna ennai enakku ungal unga ungalukku ungaloda naan nan naanga pannanum pannunga panna panren
pannalam kaanom kaanala venum vendum irukku iruku illa illai epdi eppadi enga engae yenna sollunga anuppunga
tholainjiruchu tholanjiruchu tholanjirichu tholainthathu seiyanum seiyya aachu achu poganum vanakkam nandri sari
ippo inga anga aana athu ithu edhu yaaru sollu solunga sonna kelu theriyum theriyala melathiga melathika mela
vibarangal vibarangala vibaram vivaram vivarangal anuppu anupu anupunga anuppi kudu kudunga kodunga thaanga venuma
eppo ethuku ennoda neenga nenga ungaluku la kitta kooda mattum podhum pothum pannu paaru paarunga seri romba konjam
innum adhu idhu ethu entha antha intha pathi patri thaan dhaan""".split())


# A message that is only a greeting (any language) gets this English welcome; after that Sahaya follows the user's
# language. Fixed text: instant, and the same on every channel.
_GREETING_WORDS = set("""hi hii hiii hey heyy hello helo hallo hai hay yo ayubowan ayubowan aayubowan vanakkam vanakam
namaste namaskaram good morning afternoon evening day sahaya there dear sir madam miss bro""".split()) | {
    "ආයුබෝවන්", "හායි", "හලෝ", "හෙලෝ", "වණක්කම්", "வணக்கம்", "ஹாய்", "ஹலோ", "ஆயுபோவன்"}
GREETING_REPLY = (
    "Hello! 👋 I'm *Sahaya*, your assistant for Sri Lankan government services — NIC, passports, driving licences, "
    "birth, marriage and death certificates, vehicle transfers and more.\n"
    "You can write to me in English, සිංහල or தமிழ் (Singlish and Tanglish are fine too). How can I help you?"
)


def is_greeting(text: str) -> bool:
    """True if the message is only a greeting such as "hi", "hello Sahaya", "ayubowan", "வணக்கம்" (with emoji/punctuation)."""
    # Split on spaces/punctuation only: Sinhala and Tamil vowel signs are not "word" characters for \w.
    words = [w for w in re.split(r"[\s.,!?;:'\"()\-–—]+", text.lower()) if w]
    words = [w for w in words if any(unicodedata.category(c)[0] == "L" for c in w)]  # drop emoji-only parts
    return bool(words) and len(words) <= 4 and all(w in _GREETING_WORDS for w in words)


def _target_style(user_text: str) -> str:
    """The language the reply must be in, decided from the user's latest message (not the chat history)."""
    if _SI.search(user_text):
        return "Sinhala"
    if _TA.search(user_text):
        return "Tamil"
    words = re.findall(r"[a-z]+", user_text.lower())
    si, ta = sum(w in _SINGLISH for w in words), sum(w in _TANGLISH for w in words)
    if si or ta:
        return "Singlish" if si >= ta else "Tanglish"
    return "English"


def spoken_language(user_text: str) -> str:
    """The language a voice message for this user should be spoken in: "si", "ta" or "en". Singlish and Tanglish
    readers hear Sinhala and Tamil — text-to-speech reads romanised Sinhala/Tamil like English words."""
    return {"Sinhala": "si", "Singlish": "si", "Tamil": "ta", "Tanglish": "ta"}.get(_target_style(user_text), "en")


_voice_said: dict[str, str] = {}  # user -> what the voice message of Sahaya's last reply said


def note_voice_message(user_id: str, spoken: str) -> None:
    """Remember that the last reply was a voice message, and what it said. The user's next message gets a one-time
    note about it, so "more details" is answered with another voice message that adds what this one left out.
    (Not put in the history: the model copied such notes into its replies.)"""
    _voice_said[user_id] = spoken


def _needs_style_pass(user_text: str, answer: str) -> bool:
    """Skip the extra step when it can't change anything: a script message whose reply is already in that script."""
    if _SI.search(user_text) or _TA.search(user_text):
        words = re.findall(r"[A-Za-z]{3,}", re.sub(r"https?://\S+", "", answer))
        return len(words) > 12  # many English words left in a Sinhala/Tamil reply
    return True  # Latin letters: English, Singlish or Tanglish — the reply may follow older messages, so check


_LINK = re.compile(r"https?://[^\s)>\]]+")


def _mask_links(text: str) -> tuple[str, list[str]]:
    """Swap links (official sources, forms) for [[L1]], [[L2]]… so a rewrite/translation can't shorten or change them."""
    links = _LINK.findall(text)
    for i, link in enumerate(links, 1):
        text = text.replace(link, f"[[L{i}]]", 1)
    return text, links


def _unmask_links(text: str, links: list[str]) -> str | None:
    """Put the exact links back. None if the model dropped a marker or wrote a link of its own."""
    if _LINK.search(text) or any(f"[[L{i}]]" not in text for i in range(1, len(links) + 1)):
        return None
    for i, link in enumerate(links, 1):
        text = text.replace(f"[[L{i}]]", link)
    return text


def _numbers(text: str) -> set[str]:
    """Every number in the text (fees, phone numbers, dates, times), outside links. A rewrite must keep them all."""
    return {n.replace(",", "") for n in re.findall(r"\d+(?:[.,]\d+)*", _LINK.sub("", text))}


def _tidy(text: str) -> str:
    """Remove the <<< >>> delimiters and invisible characters a model sometimes copies into its answer."""
    text = re.sub(r"[​⁠﻿]", "", text.strip())
    return text.removeprefix("<<<").removesuffix(">>>").strip()


def _same_words(a: str, b: str) -> bool:
    """True if two texts are the same words (ignoring case and punctuation) — catches a rewrite that just repeats
    the user's message instead of rewriting the reply."""
    words = lambda t: re.findall(r"\w+", t.lower())
    return words(a) == words(b) or (len(words(b)) >= 2 and words(a)[:len(words(b))] == words(b))


def _faithful(original: str, rewritten: str | None) -> str | None:
    """The rewritten text with the exact links put back, or None if a link or any number (fee, phone, date) changed."""
    if not rewritten:
        return None
    masked, links = _mask_links(original)
    restored = _unmask_links(rewritten, links)
    if restored is None or _numbers(restored) != _numbers(original):
        return None
    return restored


def _wrong_script(target: str, text: str) -> bool:
    """English, Singlish and Tanglish replies are written in English letters. Sinhala or Tamil script in them means the
    rewrite slipped (seen in the evaluation: "Engu விண்ணப்பிக்க" in a Tanglish reply). The ✅ approval line is ignored:
    _fix_approval_line sets it afterwards."""
    if target not in ("English", "Singlish", "Tanglish"):
        return False
    body = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("✅"))
    return bool(_SI.search(body) or _TA.search(body))


async def _match_style(user_text: str, answer: str) -> str:
    masked, _ = _mask_links(answer)
    target = _target_style(user_text)
    for attempt in range(2):
        try:
            response = await _get_client().aio.models.generate_content(
                model=os.getenv("STYLE_MODEL", "gemini-3.5-flash-lite"),
                contents=STYLE_PROMPT.format(target=target, target_note=_TARGET_NOTES[target], reply=masked),
                config=types.GenerateContentConfig(temperature=0 if attempt == 0 else 0.3),
            )
        except Exception as e:
            logger.warning("Chat style pass skipped ({})", type(e).__name__)
            return answer
        restored = _faithful(answer, _tidy(response.text or ""))
        echoed = restored is not None and _same_words(restored, user_text) and not _same_words(answer, user_text)
        if restored is not None and not echoed and not _wrong_script(target, restored):
            return restored
        logger.warning(f"Style pass attempt {attempt + 1} changed a link or a number, or used the wrong script; retrying")
    return answer  # never send a rewritten fee or link: the original reply is correct


TRANSLATE_PROMPT = """\
You are translating a WhatsApp/Telegram message for a Sri Lankan citizen into {language}.
Translate every sentence and label (steps, document names, "Documents:", "Office:", "Source:", the note about
calling to confirm). Keep exactly as they are: office names, place names, "NIC", phone numbers, opening hours,
link markers like [[L1]], emoji, source names like "Google Maps" or "ds.gov.lk", and the *bold* / numbered / • list formatting.
Do not add or remove any facts. Reply with the translated message only — no quotes, no explanations.

Message to translate:
{text}"""


_SCRIPT = {"si": (0x0D80, 0x0DFF), "ta": (0x0B80, 0x0BFF)}


def _clean_script(text: str, lang: str) -> bool:
    """True if every letter is Latin, Sinhala or Tamil (office names can contain either Sri Lankan script).
    Catches flash-lite slips such as Arabic, Telugu, Malayalam or Myanmar letters inside a Sinhala/Tamil word."""
    def ok(c: str) -> bool:
        cp = ord(c)
        return (
            cp < 0x0250                              # Latin incl. accents
            or any(lo <= cp <= hi for lo, hi in _SCRIPT.values())
            or 0xFE00 <= cp <= 0xFE0F                # emoji variation selectors (e.g. in 🗺️)
            or c in "‌‍"                   # joiners used in Sinhala
            or unicodedata.category(c)[0] not in "LM"  # digits, punctuation, symbols, emoji
        )
    return all(ok(c) for c in text) and "_" not in re.sub(r"https?://\S+", "", text)


async def translate(text: str, lang: str) -> str | None:
    """Translate a details message into Sinhala ("si") or Tamil ("ta") script.
    Returns None if no clean translation could be made (the caller then sends the English text)."""
    language = {"si": "Sinhala (Sinhala script)", "ta": "Tamil (Tamil script)"}.get(lang)
    if not language:
        return text
    masked, links = _mask_links(text)
    for attempt in range(2):
        try:
            response = await _get_client().aio.models.generate_content(
                # gemini-3.5-flash: clean Sinhala/Tamil in ~10 s; flash-lite was faster but mixed in other scripts.
                model=os.getenv("TRANSLATE_MODEL", "gemini-3.5-flash"),
                contents=TRANSLATE_PROMPT.format(language=language, text=masked),
                config=types.GenerateContentConfig(temperature=0),
            )
            out = _faithful(text, _tidy(response.text or ""))
            if out and _clean_script(out, lang):
                return out
            logger.warning(f"Translation attempt {attempt + 1} had letters from other scripts or changed a link or "
                           f"number; retrying")
        except Exception as e:
            logger.warning("Translation attempt {} failed ({})", attempt + 1, type(e).__name__)
    return None


TRANSCRIBE_PROMPT = """\
Transcribe this voice message word for word. NEVER translate.
First decide which language was actually spoken (English, Sinhala or Tamil), then write it in that language:
- English speech -> English text (even if the speaker has a Sri Lankan accent).
- Sinhala speech -> Sinhala script. Tamil speech -> Tamil script.
- English words mixed into Sinhala or Tamil speech -> keep those words in English letters.
Reply with the transcript only — no notes, no labels. If nothing clear was said, reply with an empty line."""


async def transcribe(audio: bytes, mime_type: str = "audio/ogg") -> str | None:
    """Text of a voice note (any of Sahaya's languages), or None if nothing clear was said."""
    try:
        response = await _get_client().aio.models.generate_content(
            model=os.getenv("TRANSCRIBE_MODEL", "gemini-3.5-flash-lite"),
            contents=[types.Part.from_bytes(data=audio, mime_type=mime_type), TRANSCRIBE_PROMPT],
            config=types.GenerateContentConfig(temperature=0),
        )
        text = (response.text or "").strip()
        return text or None
    except Exception as e:
        logger.error("Transcription failed ({})", type(e).__name__)
        return None


# Web chat only: the page shows the full record and office card in a side panel, so the reply itself stays short.
WEB_PANEL_NOTE = """

Web page side panel:
- This user is on the Sahaya website. Next to the chat, a panel shows the full record you found: documents (as a
  checklist), steps, fees, time, where to apply, official form links and the source with its approval label; and the
  office card (address, phone, hours, map).
- So keep the reply SHORT: 2-4 sentences in the user's language with the most important point (e.g. the first step
  and how many documents), then say the full checklist is in the panel on the right. Don't list every document, step
  or link again. Still end with the source line and the approval line, as usual.
- If you ask a clarifying question (options), just ask it; the panel shows the choices as buttons."""


# The last service each user was given (user_id -> record_id). The chat history keeps only the text, so without this
# "send me the form" in a later message left the model guessing the record_id — and a wrong guess made it say it
# couldn't send the form.
_last_service: dict[str, str] = {}


def last_service(user_id: str) -> str:
    """record_id of the service last found for this user, or ""."""
    return _last_service.get(user_id, "")


def _recording_tools(details: dict, user_id: str | None = None) -> list:
    """search_gov_kb / find_office wrappers that also keep what they found, for the web chat's side panel (details)
    and the user's last service (for send_form). functools.wraps keeps the name, signature and docstring the model sees."""

    @functools.wraps(search_gov_kb)
    async def search_gov_kb_recorded(query: str, lang: str = "en") -> dict:
        result = await search_gov_kb(query, lang)
        if result.get("found") and result.get("options"):
            details["options"] = result["options"]
        elif result.get("found") and result.get("record_id"):
            details["service"] = result
            details.pop("options", None)
            if user_id:
                _last_service[user_id] = result["record_id"]
        return result

    @functools.wraps(find_office)
    async def find_office_recorded(place: str, lang: str = "en") -> dict:
        result = await find_office(place, lang)
        if result.get("found"):
            details["office"] = result
        return result

    return [search_gov_kb_recorded, find_office_recorded]


_GOV_LINK = re.compile(r"https?://\S*\.gov\.lk", re.IGNORECASE)


def _ungrounded(found: dict, answer: str) -> bool:
    """The search said "two services could match" and no record was found afterwards, yet the answer cites an official
    source or the officer-approval line: it answered from general knowledge instead of asking which one applies.
    (Seen in the evaluation: a made-up rmv.gov.lk source with "Approved by Sahaya officer".)"""
    return bool(found.get("options")) and not found.get("service") and bool(_GOV_LINK.search(answer) or "✅" in answer)


# The approval line is fixed text, not model output: the language pass once wrote it half in Malayalam script.
APPROVAL_LINE = {
    "English": "✅ Approved by Sahaya officer",
    "Sinhala": "✅ Sahaya නිලධාරියෙකු විසින් අනුමත කර ඇත",
    "Tamil": "✅ Sahaya அதிகாரியால் அங்கீகரிக்கப்பட்டது",
    "Singlish": "✅ Sahaya officer kenek approve karala",
    "Tanglish": "✅ Sahaya officer approve pannirukkanga",
}


def _fix_approval_line(answer: str, found: dict, target: str) -> str:
    """When the answer used an officer-approved record, its ✅ line is replaced by the fixed text for the language.
    If the model wrote the approval line without the ✅ (seen after translation), the fixed line goes right after the
    Source line, replacing a short line there (the reworded approval line)."""
    service = found.get("service") or {}
    if not service.get("approval"):
        return answer
    line = APPROVAL_LINE[target]
    if re.search(r"^✅", answer, flags=re.MULTILINE):
        return re.sub(r"^✅.*$", line, answer, flags=re.MULTILINE)
    lines = answer.split("\n")
    url = service.get("source_url") or "\0"
    at = next((i for i in range(len(lines) - 1, -1, -1) if url in lines[i]), None)
    if at is None:
        return answer.rstrip() + "\n" + line
    after = lines[at + 1] if at + 1 < len(lines) else ""
    reworded = after.strip() and len(after) < 80 and not re.search(r"\d|\?|https?://", after)
    return "\n".join(lines[:at + 1] + [line] + lines[at + (2 if reworded else 1):])


def _which_one(options: list[dict]) -> str:
    choices = "\n".join(f"{i}. {o['service']}" for i, o in enumerate(options, 1))
    return f"Which of these is your situation?\n{choices}\nReply with the number or tell me in your own words."


async def reply(user_id: str, text: str, extra_tools: list | None = None, details: dict | None = None) -> str:
    """Answer one text message, keeping a short per-user history.
    extra_tools: channel-specific Python functions the model may call (e.g. Telegram's call_me_back).
    details: optional dict; when given, the service record / office / options found for this answer are put in it
    (the web chat shows them in its side panel). Only the public record fields are included."""
    history = _history[user_id]
    if is_greeting(text):  # "hi" -> always start in English; the user's next message decides the language
        history.append(types.Content(role="user", parts=[types.Part(text=text)]))
        history.append(types.Content(role="model", parts=[types.Part(text=GREETING_REPLY)]))
        return _whatsapp_format(GREETING_REPLY)
    # Tell the model which language THIS message is in, so it doesn't carry on in the style of older messages.
    target = _target_style(text)
    hint = f"\n\n[Reply language: {target} — {_TARGET_NOTES[target]}]"
    if said := _voice_said.pop(user_id, None):
        hint += (f"\n[Your last reply was sent as a voice message. It said: \"{said[:600]}\". If the user now asks for "
                 "more details or to go on, call send_voice_message again with what it left out — unless they ask "
                 "for text. Never write this note in your reply.]")
    contents = list(history) + [types.Content(role="user", parts=[types.Part(text=text + hint)])]
    model = os.getenv("CHAT_MODEL", "gemini-3.5-flash-lite")
    found = details if details is not None else {}  # what the tools found for this answer (also used for the guard)

    try:
        response = await _get_client().aio.models.generate_content(
            # flash-lite answers in seconds; gemini-3.8-flash was taking 1-2+ minutes per reply.
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=CHAT_INSTRUCTION + (WEB_PANEL_NOTE if details is not None else ""),
                # google-genai calls these Python functions automatically
                tools=[*_recording_tools(found, user_id), *(extra_tools or [])],
            ),
        )
        answer = (response.text or "").strip()
        if _ungrounded(found, answer):
            logger.warning("Chat answer cited a source without a record; asking which service applies instead")
            answer = _which_one(found["options"])
        if answer and _needs_style_pass(text, answer):
            answer = await _match_style(text, answer)  # the fast model tends to paste English records as-is
        answer = _fix_approval_line(answer, found, target)
        answer = _whatsapp_format(answer) or FALLBACK_REPLY
    except Exception as error:
        details = getattr(error, "details", None)
        response_error = details.get("error", {}) if isinstance(details, dict) else {}
        error_info = response_error.get("details") if isinstance(response_error, dict) else None
        reasons = [
            entry["reason"]
            for entry in (error_info if isinstance(error_info, list) else [])
            if isinstance(entry, dict)
            and isinstance(entry.get("reason"), str)
            and re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", entry["reason"])
        ]
        logger.error(
            "Chat model {} failed ({}, code={}, reason={})",
            model,
            type(error).__name__,
            getattr(error, "code", None),
            ", ".join(reasons) or "unavailable",
        )
        return FALLBACK_REPLY

    history.append(types.Content(role="user", parts=[types.Part(text=text)]))
    history.append(types.Content(role="model", parts=[types.Part(text=answer)]))
    return answer


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    question = " ".join(sys.argv[1:]) or "I lost my NIC. What should I do?"
    print(asyncio.run(reply("cli-test", question)))
