# Sahaya voice (Daya)

Voice assistant prototype: **Pipecat 1.17 + Gemini Live (`gemini-3.8-live`)**, talking Sinhala, Tamil and English
through a browser call page. Answers come from the `search_gov_kb` tool (knowledge base of official records).

| File | What it does |
|---|---|
| `bot.py` | Pipeline (mic → Gemini Live → speaker) and the dev server at http://localhost:7860 |
| `prompt.py` | Sahaya system instruction + greeting |
| `tools.py` | Shared tool contract: `search_gov_kb()` (knowledge base), `find_office()`, `send_to_chat` |
| `kb.py`, `kb/records.json` | Knowledge base: service records written from official pages, approved by a person, meaning-based search |

### Knowledge base (`kb.py`)
- `kb/records.json` — 15 services, each written only from official pages, with `source_url`, fees, where to apply,
  time and the official `forms`; unknown fields are left empty, and where two official pages disagree the record says so:
  | Department | Records |
  |---|---|
  | Registration of Persons (drp.gov.lk) | `nic_first_time`, `nic_lost`, `nic_damaged` (no police report needed) |
  | Registrar General (rgd.gov.lk) | `birth_certificate_copy`, `marriage_certificate_copy`, `death_certificate_copy` |
  | Immigration (immigration.gov.lk) | `passport_new` (incl. online), `passport_child`, `passport_lost` |
  | Motor Traffic (dmt.gov.lk) | `driving_licence_new`, `driving_licence_renewal`, `driving_licence_lost_damaged`, `vehicle_ownership_transfer`, `vehicle_revenue_licence` |
  | Registrar of Companies (drc.gov.lk) | `company_registration` |

  `business_registration` is `needs_source`: no official page was found, so Sahaya gives no steps.
- Every record starts as `draft`. Check it against its source, then approve:
  `python kb.py list` · `python kb.py approve nic_damaged` (shown as "Approved by Sahaya officer" — no names or dates) · `python kb.py search "my ID got wet"`.
  Drafts are used with the label "official website; not yet checked by an officer" (`KB_ALLOW_DRAFTS=false` = approved only).
- Search uses Gemini embeddings (`gemini-embedding-2`, cached in `kb/index.json`, refreshed when a record changes);
  if two records about the same thing are close (e.g. "I need a new NIC") Sahaya asks one question (lost or damaged?).
  Keyword fallback if the embedding call fails.

### Official forms (`forms.py`)
- "Send me the form" → on **Telegram** (chat and calls) Sahaya downloads the official PDF from the government website
  and sends it as a file with the official link; if the download fails it sends the link only. On WhatsApp/web it
  writes the form name and official link.
- The model only passes a record id — it never chooses a URL. Form links must be `https://….gov.lk` (checked when the
  records load and again after redirects), the file must really be a PDF, max 3 forms per request. Cached for 7 days
  in `kb/forms_cache/` (git-ignored). Test: `python forms.py birth_certificate_copy`.
- Chat replies keep links exact: links are masked before the Singlish/Tanglish rewrite and the Sinhala/Tamil
  translation and put back afterwards (if a link is dropped or changed, the original text is used).
| `quiet.py` | Quiet mode: "stop talking" / "shut up" / "be quiet" (English, Sinhala, Tamil, Singlish, Tanglish) silences Sahaya until the caller says "Sahaya" |

| `office.py` | `find_office(place)`: finds the Divisional Secretariat for **any** village/town/city in Sri Lanka with a live Google Search (Gemini grounding) |

### Office lookup (`find_office`)
- Works for any place name, typed or spoken in Sinhala, Tamil or English (incl. Singlish/Tanglish). Test:
  `python office.py Nallur`.
- Uses `gemini-3.5-flash-lite` with Google Search (~2–4 s; flash models took 15–40 s). Change with `SEARCH_MODEL`.
- Returns only what the search results say: office, district, address, phone, hours, map link, the source websites
  and `official_source` (true when a source is a `*.gov.lk` site). Missing details stay empty — Sahaya says it
  doesn't have them. If a search returns no source pages, contact details are dropped (office name only).
- Same village name in several districts → `ambiguous` + candidates, Sahaya asks which district. Unknown place →
  asks the user to repeat or name the nearest town.
- Sahaya always says the details came from a web search and asks the user to call and confirm before travelling.
  Requirements and documents still come only from `search_gov_kb`.
- Each lookup is a small paid Vertex call (from the credit); repeated places are cached in memory.

## Telegram: real calls and chat on the "Sahaya" account

A normal Telegram account named **Sahaya** (a "userbot", not a bot) answers real Telegram voice calls with the same
voice pipeline, and replies to text messages with the same chat agent.

| File | What it does |
|---|---|
| `telegram_login.py` | One-time login; you type the Telegram code yourself. Creates `sahaya.session` (secret, git-ignored) |
| `telegram_call.py` | Answers calls (py-tgcalls + Telethon), bridges call audio ↔ the Pipecat pipeline, replies to messages |

Setup once:
1. A **dedicated SIM/number** for the Sahaya account (not a personal one — automated accounts can be limited or banned).
   In Telegram: name "Sahaya", photo, Settings → Privacy → Calls → Everybody, two-step verification on.
2. https://my.telegram.org → API development tools → create an app → put `TG_API_ID`, `TG_API_HASH`, `TG_PHONE` in `.env`.
3. `.venv\Scripts\python telegram_login.py` (type the code from the Sahaya Telegram app).

Run: `.venv\Scripts\python telegram_call.py` — call the Sahaya contact from any Telegram account.

During a Telegram call the caller can say **"send the details to my chat"**: `send_to_chat` sends only what they asked
for (office card, checklist, the latest topic, or everything), built only from results found in the call. Sinhala and
Tamil messages are translated and checked for wrong-script letters; if the check fails, the English text is sent.
Several people can call at the same time — up to `TG_MAX_CALLS` (default 3); each call is its own Gemini Live
session with its own memory and quiet mode. When all lines are busy a new caller is declined. Text messages,
voice notes and locations from many users are handled in parallel, each user with their own chat history.

More on Telegram:
- **🎤 Voice notes** (`voice_reply.py`, `chat.transcribe`): Sahaya writes down what was said (in the language actually
  spoken — never translated), answers with the normal chat agent, and replies in text **and** as a voice note
  (Gemini text-to-speech, OGG/Opus).
- **📍 Shared location** (`office.place_from_location`): 📎 → Location → the village/town and district (OpenStreetMap
  reverse geocoding, ~1 s; Google Maps as fallback) → the normal office card. Coordinates are only sent to that lookup
  with a generic app name — never stored or logged.
- **📞 "Call me back"**: the chat agent has a `call_me_back` tool on Telegram only. Sahaya calls the user (rings for
  30 s); at most one call-back per user per 10 minutes and only when a call line is free. Outgoing calls from an automated
  account carry a higher risk of Telegram limits — use only when the user asks. If the user's Telegram privacy
  settings block calls, Sahaya explains how to allow them (Settings → Privacy and Security → Calls → Everybody, or
  add Sahaya to contacts); a call that never rang doesn't start the 10-minute wait.

### Chat language
- A message that is only a greeting ("hi", "ayubowan", "vanakkam", "ආයුබෝවන්", "வணக்கம்") gets a fixed English
  welcome that says the user can write in English, Sinhala or Tamil.
- After that every reply follows the user's **latest** message — English, Singlish, Tanglish, Sinhala or Tamil —
  not earlier ones (`chat._target_style`).
- Rewrites and translations keep links exact and must keep every number (fees, phone numbers, dates); otherwise the
  original wording is sent.

### Quiet mode and responsible behaviour
- The caller's words come from Gemini Live's transcription. `QuietListener` (before the LLM) switches quiet mode on/off;
  `QuietGate` (after the LLM) cuts off current speech and drops all of Sahaya's audio while quiet.
- Gemini may write down the caller's words in another script (e.g. English "stop talking" as Sinhala), so phrases are
  listed in every script. Short words like "stop" count only in sentences of three words or fewer.
- The prompts tell Sahaya to use simple words, never ask for or repeat personal details (NIC numbers, addresses),
  never promise outcomes, say it is an AI assistant when asked, stay on public-service topics, and give
  emergency numbers (Police 119, Ambulance 1990) when someone is in danger.

## Run (Windows PowerShell)

```powershell
cd sahaya-voice
python -m venv .venv                      # once
.venv\Scripts\python -m pip install -r requirements.txt   # once
copy .env.example .env                    # once, then edit if needed
gcloud auth application-default login     # once (Vertex AI uses your Google login)
.venv\Scripts\python bot.py
```

Open http://localhost:7860, click **Connect**, allow the microphone and talk.

## Billing / auth
- Default `USE_VERTEX=true`: Vertex AI in project `sahaya-devfest`, paid from the GCP credits. API keys are blocked by
  the org policy, so it uses Application Default Credentials.
- Backup: set `USE_VERTEX=false` and `GOOGLE_API_KEY=<AI Studio key>` to use the free tier.
- If the session fails to connect with a region error, try `GOOGLE_CLOUD_LOCATION=us-east4` or another Live-enabled region.

## WhatsApp chat + call (Meta Cloud API + ngrok)

One WhatsApp number, one webhook (`whatsapp_server.py`, port 7861):
- **Text message** → `chat.py` (Gemini Flash + the same `search_gov_kb`) → reply in the user's language/style
  (Sinhala, Tamil, English, Singlish, Tanglish).
- **Call** → the same voice pipeline as the web call (`bot.py`). Calls the citizen makes are free.
- Photo / voice note → short "please type or call" reply (documents are handled by the vision/forms work).

| File | What it does |
|---|---|
| `whatsapp_server.py` | Meta webhook: verifies signatures, routes messages → chat, calls → voice bot |
| `chat.py` | WhatsApp text agent; test locally with `python chat.py "mage NIC eka nathi una"` |

### Channel preview (simulator) — before Meta verification
```powershell
.venv\Scripts\python whatsapp_server.py          # then open http://localhost:7861/simulator
```
A phone-style chat page that runs the **same** message handling (`_handle_message` → `chat.reply` → `search_gov_kb`)
and the **same** voice pipeline (`bot.bot`) as real WhatsApp. Type or tap a sample chip to chat, 📷 to send a "photo",
📞 to talk. It is labelled as a simulator and is not connected to WhatsApp.

One-time setup (developers.facebook.com):
1. Create an app (use case: WhatsApp / "Connect with customers through WhatsApp"); WhatsApp → API Setup gives a
   **test number**, **Phone number ID** and a **temporary access token** (expires in 24 h). Add your own WhatsApp number as a recipient.
2. Fill `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET` (App settings → Basic) in `.env`.
   `WHATSAPP_WEBHOOK_VERIFICATION_TOKEN` is already generated.
3. Turn **calling on** for the number (phone number → Call settings), if Meta shows it for test numbers.

Each time:
```powershell
.venv\Scripts\python whatsapp_server.py          # WhatsApp chat + calls on port 7861
ngrok http 7861                                   # copy the https host
.venv\Scripts\python bot.py                       # optional: web call on port 7860
```
In Meta: WhatsApp → Configuration → Webhook: Callback URL `https://<ngrok-host>/whatsapp`, Verify token = the value in `.env`,
then subscribe to the **messages** and **calls** fields. On your phone: message the test number (chat), or tap 📞 (call).

## Phone call (Twilio + ngrok) — skipped: no Twilio trial in Sri Lanka

One-time setup:
1. Twilio trial account: verify your mobile, get a trial number, enable **Sri Lanka** in Voice → Settings → Geo permissions.
2. Fill `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_NUMBER`, `MY_PHONE` (format `+94...`) in `.env`.
3. ngrok account: `ngrok config add-authtoken <your-token>`.

Each time (three terminals):
```powershell
ngrok http 7860                                            # 1: copy the host, e.g. abcd-1234.ngrok-free.app
# put that host in .env as NGROK_HOST=abcd-1234.ngrok-free.app
.venv\Scripts\python bot.py -t twilio -x abcd-1234.ngrok-free.app   # 2: bot (web call still works too)
.venv\Scripts\python call_me.py                            # 3: Twilio rings MY_PHONE
```
Answer, press a key after the trial message, and talk to Sahaya.
To call **in** instead: Twilio number → "A call comes in" → Webhook `https://<ngrok-host>/` (HTTP POST).

| File | What it does |
|---|---|
| `call_me.py` | Asks Twilio to call `MY_PHONE` and stream the call to `wss://<NGROK_HOST>/ws` |

## Next
- An officer checks each draft record against its source and approves it (`python kb.py approve <id>`).
