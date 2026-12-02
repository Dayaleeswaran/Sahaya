"""find_office: look up the Divisional Secretariat for ANY village, town or city in Sri Lanka with a live Google Search.

Gemini searches the web (Google Search grounding) and returns only what the results say. We add the sources and
mark whether any of them is an official government site (*.gov.lk). Nothing is guessed: missing details stay null.
Shared by the voice bot (tools.py) and WhatsApp chat (chat.py).

Local test:  python office.py Dalugama
"""

import asyncio
import json
import os
import re
import sys
import time
from difflib import SequenceMatcher

import aiohttp
from dotenv import load_dotenv
from google import genai
from google.genai import types
from loguru import logger

load_dotenv(override=True)

CONFIRM_NOTE = "Found with a web search. Please call the office to confirm before you travel."
_client: genai.Client | None = None
_cache: dict[str, dict] = {}

# Plain labelled lines (not JSON): Gemini only attaches its web sources to normal text answers.
SEARCH_PROMPT = """\
A person in Sri Lanka lives in "{place}". (The name may be in Sinhala, Tamil or English script, or spelled the way
it sounds.) Search the web and find the Divisional Secretariat (DS / Pradeshiya Lekam Karyalaya / பிரதேச செயலகம்)
responsible for residents of that place — by where the person lives, not the nearest building — with its address,
phone number and opening hours. Prefer official sources: *.gov.lk, District and Divisional Secretariat websites.

Use ONLY facts from the search results. Write "unknown" for anything not found. Never guess a phone number,
address or opening hours. If the place is a well-known town or city (e.g. Polonnaruwa, Kandy, Galle), it means
that town itself: give the DS office that covers the town (e.g. Polonnaruwa town -> Thamankaduwa DS). Use
STATUS: ambiguous ONLY for a village name that really exists in more than one district, and list the options.
The name may be misheard or misspelled (it often comes from speech recognition, e.g. "Thaniakal" for "Thonikkal").
Match it to the closest real place. If the village still can't be matched but a town or district is also given
(e.g. "Vavuniya, Thaniakal"), answer for that town. Use STATUS: not_found only if nothing in it is a place in
Sri Lanka.

Cite the sources you used. Answer in exactly these lines, then a last line SOURCES: with the websites:
STATUS: found | ambiguous | not_found
PLACE: <place name in English>
DISTRICT: ...
OFFICE: <name> Divisional Secretariat
ADDRESS: ...
PHONE: ...
HOURS: ...
CANDIDATES: <place> (<district>) - <office>; <place> (<district>) - <office>
"""


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        if os.getenv("USE_VERTEX", "true").lower() == "true":
            _client = genai.Client(vertexai=True, project=os.environ["GOOGLE_CLOUD_PROJECT"],
                                   location=os.getenv("CHAT_LOCATION", "global"))
        else:
            _client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    return _client


MAPS_PROMPT = """\
Using Google Maps, find the listing for "{office}" in {district} district, Sri Lanka
(the Divisional Secretariat that serves residents of "{place}").
Use ONLY Google Maps data. Write "unknown" for anything the listing does not show.
Answer in exactly these lines:
NAME: <name on Google Maps>
ADDRESS: ...
PHONE: ...
HOURS: <one line, days in order from Monday, e.g. Mon-Fri 8:30 AM-4:15 PM; Sat-Sun closed>
"""

# Same lookup but by place only, so it can run at the same time as the web search. Two wordings are sent at once
# because Google Maps grounding sometimes returns no listing for one wording but does for the other.
MAPS_BY_PLACE_WORDINGS = [
    'the Divisional Secretariat (DS) office that serves residents of "{place}", Sri Lanka',
    '"Divisional Secretariat" office for {place} in Sri Lanka (Pradeshiya Lekam Karyalaya / பிரதேச செயலகம்)',
]
MAPS_BY_PLACE_PROMPT = """\
Using Google Maps, find {target}.
(The place name may be in Sinhala, Tamil or English script.)
Use ONLY Google Maps data. Write "unknown" for anything the listing does not show.
Answer in exactly these lines:
NAME: <name on Google Maps>
ADDRESS: ...
PHONE: ...
HOURS: <one line, days in order from Monday, e.g. Mon-Fri 8:30 AM-4:15 PM; Sat-Sun closed>
"""


_NAME_NOISE = {"divisional", "secretariat", "secretariats", "secretary", "ds", "office", "the", "of", "and", "-",
               "sri", "lanka", "district", "pradeshiya", "lekam", "karyalaya", "town", "four", "gravets"}


def _same_office(office: str, maps_name: str) -> bool:
    """Does the Google Maps listing look like the office the web search named? A shared distinctive word, allowing
    small spelling differences (e.g. "Hambantota" vs "Hambanthota")."""
    words = lambda s: {w for w in re.findall(r"[a-z]+", (s or "").lower()) if w not in _NAME_NOISE and len(w) > 2}
    # "Vavuniya" and "Vavuniya South" are different offices: the direction words must agree.
    directions = {"north", "south", "east", "west", "central"}
    if (words(office) & directions) != (words(maps_name) & directions):
        return False
    return any(SequenceMatcher(None, a, b).ratio() >= 0.85 for a in words(office) for b in words(maps_name))


async def _maps_details(office: str | None, district: str | None, place: str, wording: int = 0) -> dict | None:
    """Address, phone and opening hours from a Google Maps listing (None if no listing found).
    With office=None it searches by place only, so it can run alongside the web search."""
    prompt = (MAPS_PROMPT.format(office=office, district=district or "its", place=place) if office
              else MAPS_BY_PLACE_PROMPT.format(target=MAPS_BY_PLACE_WORDINGS[wording].format(place=place)))
    try:
        response = await asyncio.wait_for(
            _get_client().aio.models.generate_content(
                model=os.getenv("SEARCH_MODEL", "gemini-3.5-flash-lite"),
                contents=prompt,
                config=types.GenerateContentConfig(tools=[types.Tool(google_maps=types.GoogleMaps())], temperature=0),
            ),
            timeout=float(os.getenv("OFFICE_SEARCH_TIMEOUT", "15")),
        )
        chunks = response.candidates[0].grounding_metadata.grounding_chunks or []
    except Exception as e:
        logger.warning(f"Maps lookup for {office!r} failed: {type(e).__name__}: {e}")
        return None
    listing = next((ch.maps for ch in chunks if getattr(ch, "maps", None) and ch.maps.uri), None)
    if listing is None:
        return None  # no Google Maps listing behind the answer: don't trust its details
    fields = _parse_lines(response.text, require_status=False)
    return {**fields, "maps_title": (listing.title or "").removesuffix(" - Google Maps"), "maps_url": listing.uri}


def _parse_lines(text: str, require_status: bool = True) -> dict:
    fields = {}
    for line in (text or "").splitlines():
        m = re.match(r"\s*\**\s*([A-Z]+)\s*\**\s*:\s*(.*)", line)
        if m:
            value = m.group(2).strip().strip("*").strip()
            fields[m.group(1).lower()] = None if value.lower() in {"", "unknown", "n/a", "none", "null"} else value
    if require_status and "status" not in fields:
        raise ValueError(f"unexpected search answer: {text[:120]!r}")
    return fields


def _candidates(raw: str | None) -> list[dict]:
    out = []
    for part in (raw or "").split(";"):
        m = re.match(r"\s*(.+?)\s*\((.+?)\)\s*-\s*(.+?)\s*$", part)
        if m:
            out.append({"place": m.group(1), "district": m.group(2), "office": m.group(3)})
    return out[:5]


def _sources(response) -> list[dict]:
    seen, out = set(), []
    try:
        chunks = response.candidates[0].grounding_metadata.grounding_chunks or []
    except (AttributeError, IndexError, TypeError):
        return out
    for chunk in chunks:
        web = getattr(chunk, "web", None)
        if not web:
            continue
        name = web.domain or web.title or ""
        if name and name not in seen:
            seen.add(name)
            out.append({"site": name, "title": web.title, "url": web.uri})
    return out[:5]


def _source_summary(maps: bool, official: bool, sources: list[dict]) -> str:
    parts = ["Google Maps listing"] if maps else []
    web = [s["site"] for s in sources if s["site"] != "Google Maps"]
    if official:
        parts.append("the official government website (ds.gov.lk)")
    elif web:
        parts.append("websites: " + ", ".join(web[:3]))
    return " and ".join(parts) if parts else "no source pages were found"


LOCATION_PROMPT = """\
Using Google Maps, what is the village or town at the user's location (latitude {lat:.5f}, longitude {lon:.5f}) in
Sri Lanka, and which district is it in? Use ONLY Google Maps data. Write "unknown" if you can't tell.
Answer in exactly these lines:
PLACE: <village or town name in English>
DISTRICT: <district name>
"""


_last_osm_call = 0.0


async def _osm_reverse(lat: float, lon: float) -> dict | None:
    """OpenStreetMap Nominatim reverse geocoding (free, ~1 s). Generic app name only; max 1 request per second."""
    global _last_osm_call
    wait = 1.0 - (time.monotonic() - _last_osm_call)
    if wait > 0:
        await asyncio.sleep(wait)
    _last_osm_call = time.monotonic()
    try:
        async with aiohttp.ClientSession(headers={"User-Agent": "sahaya-gov-assistant/0.1"}) as session:
            async with session.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 14, "accept-language": "en"},
                timeout=aiohttp.ClientTimeout(total=float(os.getenv("OSM_TIMEOUT", "8"))),
            ) as resp:
                address = (await resp.json()).get("address", {})
    except Exception as e:
        logger.warning(f"OpenStreetMap lookup failed: {type(e).__name__}: {e}")
        return None
    place = next((address[k] for k in ("village", "town", "city", "suburb", "hamlet") if address.get(k)), None)
    district = address.get("state_district") or address.get("county")
    if not place:
        return None
    return {"place": place, "district": district.removesuffix(" District") if district else None}


async def place_from_location(lat: float, lon: float) -> dict | None:
    """Village/town and district for a shared location (Telegram 📎 → Location). None if unknown.
    OpenStreetMap first (fast), Google Maps as a fallback. The coordinates are only used for this lookup — never
    stored or logged."""
    if not (5.8 <= lat <= 9.9 and 79.5 <= lon <= 82.0):  # roughly Sri Lanka
        return None
    found = await _osm_reverse(lat, lon)
    if found:
        return found
    try:
        response = await asyncio.wait_for(
            _get_client().aio.models.generate_content(
                model=os.getenv("SEARCH_MODEL", "gemini-3.5-flash-lite"),
                contents=LOCATION_PROMPT.format(lat=lat, lon=lon),
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_maps=types.GoogleMaps())],
                    tool_config=types.ToolConfig(retrieval_config=types.RetrievalConfig(
                        lat_lng=types.LatLng(latitude=lat, longitude=lon))),
                    temperature=0,
                ),
            ),
            timeout=float(os.getenv("OFFICE_SEARCH_TIMEOUT", "15")),
        )
        fields = _parse_lines(response.text, require_status=False)
    except Exception as e:
        logger.warning(f"Location lookup failed: {type(e).__name__}: {e}")
        return None
    if not fields.get("place"):
        return None
    return {"place": fields["place"], "district": fields.get("district")}


async def find_office(place: str, lang: str = "en") -> dict:
    """Find the Divisional Secretariat office responsible for any village, town or city in Sri Lanka, with its
    address, phone number, opening hours and the web sources. Call this when the user asks which office to go to,
    where their DS office is, or how to contact it. Ask for their village or town first if they have not said it.

    Args:
        place: The village, town or city where the user lives, exactly as they said it (any language or spelling).
        lang: Language the user is using: "si" (Sinhala), "ta" (Tamil) or "en" (English).
    """
    key = " ".join(place.lower().split())
    if not key:
        return {"found": False, "message": "No place given. Ask the user which village or town they live in."}
    if key in _cache:
        return _cache[key]

    # Start the Google Maps lookups now, in parallel with the web search (saves a few seconds per lookup).
    maps_task = asyncio.gather(
        *(_maps_details(None, None, place, wording=i) for i in range(len(MAPS_BY_PLACE_WORDINGS)))
    )

    response = data = None
    sources: list[dict] = []
    # One try only: contact details now come from Google Maps, so a web answer without sources is no reason to wait
    # for a second search (it only cost time). Set OFFICE_SEARCH_TRIES=2 to bring the retry back.
    for attempt in range(int(os.getenv("OFFICE_SEARCH_TRIES", "1"))):
        try:
            response = await asyncio.wait_for(
                _get_client().aio.models.generate_content(
                    # flash-lite: ~2-4 s per grounded search (flash models took 15-40 s), fast enough for a call.
                    model=os.getenv("SEARCH_MODEL", "gemini-3.5-flash-lite"),
                    contents=SEARCH_PROMPT.format(place=place),
                    config=types.GenerateContentConfig(
                        tools=[types.Tool(google_search=types.GoogleSearch())], temperature=0
                    ),
                ),
                timeout=float(os.getenv("OFFICE_SEARCH_TIMEOUT", "15")),
            )
            data = _parse_lines(response.text)
        except Exception as e:
            logger.error(f"find_office({place!r}) attempt {attempt + 1} failed: {type(e).__name__}: {e}")
            continue
        sources = _sources(response)
        if sources or not (data.get("status") or "").lower().startswith("found"):
            break
    if data is None:
        maps_task.cancel()
        return {"found": False, "message": "Could not look it up right now. Suggest asking the local Grama Niladhari."}

    official = any(s["site"].lower().rstrip(".").endswith("gov.lk") for s in sources)
    status = (data.get("status") or "").lower()
    if not sources:
        # Without web sources we cannot show where details came from: keep the office name, drop contact details.
        data.update({"address": None, "phone": None, "hours": None})
    if status.startswith("found") and data.get("office"):
        # Contact details from the office's Google Maps listing (what search engines show), web as fallback.
        found = [m for m in await maps_task if m]
        # Prefer a listing whose name matches the office the web search named.
        maps = next((m for m in found if _same_office(data["office"], m.get("name") or m["maps_title"])), None)
        if not maps:
            # The by-place search found no listing (it is sometimes flaky) or a different office: ask by office name.
            logger.info(f"Maps by place gave {[m['maps_title'] for m in found]}; looking up {data['office']!r} by name")
            maps = await _maps_details(data["office"], data.get("district"), place)
        details = {k: (maps or {}).get(k) or data.get(k) for k in ("address", "phone", "hours")}
        if maps:
            sources = [{"site": "Google Maps", "title": maps["maps_title"], "url": maps["maps_url"]}] + sources
        result = {
            "found": True,
            "place": data.get("place") or place,
            "district": data.get("district"),
            "office": data.get("office"),
            "maps_listing_name": maps["maps_title"] if maps else None,
            **details,
            "map_link": maps["maps_url"] if maps else "https://www.google.com/maps/search/?api=1&query="
                        + "+".join(f"{data.get('office')} {data.get('district') or ''} Sri Lanka".split()),
            "sources": sources,
            "official_source": official,
            # Say this exactly — never claim an official source that isn't listed here.
            "source_summary": _source_summary(bool(maps), official, sources),
            "note": CONFIRM_NOTE,
        }
    elif status.startswith("ambiguous") and _candidates(data.get("candidates")):
        result = {"found": False, "ambiguous": True, "candidates": _candidates(data.get("candidates")),
                  "message": "This place name is in more than one district. Ask which district (or nearest town)."}
    else:
        maps_task.cancel()
        result = {"found": False,
                  "message": "Could not find this place in Sri Lanka. Ask the user to repeat it or say the nearest town."}

    if not maps_task.done():
        maps_task.cancel()  # not needed (ambiguous / not found)
    logger.info(f"find_office({place!r}) ->{result.get('office') or ('ambiguous' if result.get('ambiguous') else 'not found')}"
                f" | official source: {official}")
    _cache[key] = result
    return result


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    print(json.dumps(asyncio.run(find_office(" ".join(sys.argv[1:]) or "Dalugama")), ensure_ascii=False, indent=2))
