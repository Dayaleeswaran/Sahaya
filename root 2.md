# HelaGov 🇱🇰
### Call it, chat with it, or show it a document: a trilingual Gemini assistant for Sri Lankan government services

> **Just call and ask.** Citizens can call HelaGov on **WhatsApp**, a **normal phone line** or the **website**, and speak in **Sinhala, Tamil or English**. Or they can chat in any of those, or in **Singlish / Tanglish**. HelaGov answers only from official government documents, checks their papers, explains confusing letters, and pre-fills the real form, so **one office trip is enough**.

<p align="center">
  💻 <b><a href="https://github.com/Dayaleeswaran/helagov">github.com/Dayaleeswaran/helagov</a></b> &nbsp;·&nbsp; 🎬 <b><a href="#">Demo video</a></b> &nbsp;·&nbsp; 🌐 <b><a href="#">Live app</a></b>
</p>

---

## 1. Overview

| | |
|---|---|
| **Project name** | HelaGov |
| **One-line pitch** | A voice-first, trilingual Gemini agent that elderly and non-tech-savvy citizens can simply *call* to get government services right on the first trip. |
| **Track** | Track 1: Government Digitalisation |
| **Team** | Daya · Habi · Paul · Sasi |
| **Repository** | https://github.com/Dayaleeswaran/helagov |
| **Origin** | First built for DevFest 2026: *Build something real with Google AI* |

---

## 2. Problem and impact

### The problem

Routine services such as NIC replacement, birth certificate copies and business registration often take **more than one trip**, for avoidable reasons:

| Barrier | What happens |
|---|---|
| **Information lives on paper** | Required documents, fees and steps are often only on office notice boards and printed forms. |
| **Language** | Information is Sinhala-first or English-only. Tamil speakers get letters and forms they can't fully read. |
| **Digital literacy** | Apps and portals exclude elderly and less tech-savvy citizens, but almost everyone can **make a call** or **send a WhatsApp**. |
| **Confusing letters** | Formal official letters hide deadlines and required actions. |
| **Paperwork errors** | Missing documents and wrongly filled forms lead to rejected applications. |

### Who is affected (Sri Lanka, official statistics)

| Fact | Figure |
|---|---|
| Digital literacy, whole population | **70.8%** |
| Digital literacy, ages **60–69** | **29.0%** |
| Computer literacy, whole population | 38.4% |
| People offline | 40.3% (~9.4M) |
| Population living in rural areas | ~80% |
| Population aged 65+ | 12.6% (up from 7.9% in 2012) |
| Smartphones as share of devices used to go online | ~80% |

<sub>Sources: Department of Census and Statistics computer and digital literacy survey (Jan–Jun 2025); Census 2024; DataReportal 2026.</sub>

👉 **Voice is the key.** The people who most need help are the least able to use apps, so HelaGov works through a phone call.

### What we heard on the ground
> 🗣️ *To be filled with our office visits and citizen interviews (quotes and numbers).*

### Impact in our track

| Track 1 asks for… | HelaGov |
|---|---|
| Saves time, trips, confusion | Complete checklist, document check and pre-filled form **before** leaving home |
| Works for Sinhala and Tamil speakers | Voice in si/ta/en; chat in si/ta/en + Singlish/Tanglish |
| Works for non-tech-savvy users | **Just call**, on WhatsApp or a normal phone |
| Could be adopted by a public office | Officers update service info by **photographing notices**, with no new IT system |
| Handles personal data carefully | NIC masking, no storage, sample data only in the demo |

---

## 3. Solution and Google AI

### Five ways in, one brain

```
 📱 WhatsApp call ──┐
 ☎️  Phone call ─────┼──►  🎙️ Voice agent: Gemini Live (gemini-3.8-live)
 🌐 Web call button ─┘          speaks & understands Sinhala / Tamil / English
                                      │
                                      ▼  function calling
                         ┌────────────────────────────┐
 💬 Web chat ───────┐    │   🧰 Shared HelaGov tools   │
 💬 WhatsApp chat ──┴──► │  search_gov_kb()           │ ◄── 💬 Chat agent: Gemini Flash
                         │  check_documents()         │     si / ta / en / Singlish / Tanglish
                         │  explain_letter()          │     replies in the user's language & style
                         │  prefill_form()            │
                         └─────────────┬──────────────┘
                                       ▼
                  📚 Knowledge base: official forms & documents
                  (digitised from paper with Gemini vision + officer approval)
```

### Features

| # | Feature | What it does |
|---|---|---|
| 1 | **📞 Trilingual voice agent** | Call on WhatsApp, a phone number or the website. Speak naturally in Sinhala, Tamil or English and hear the answer in the same language. Built for elderly users. |
| 2 | **💬 Code-mixed chatbot** | Web and WhatsApp chat that understands Sinhala, Tamil, English, **Singlish** and **Tanglish**, and replies in the same style. |
| 3 | **📚 Grounded answers** | Both voice and chat answer **only** from the government document knowledge base, with sources. If nothing is found, it refers the user to 1919. |
| 4 | **🏛️ Paper-to-knowledge** | Officers photograph notices, charters and forms. Gemini drafts service records, and the officer approves them before they go live. |
| 5 | **📸 Document readiness check** | Photograph your documents and get a checklist of what's present, unreadable ("retake") or missing. |
| 6 | **✉️ Explain my letter** | Photograph an official letter and hear or read what it means, the deadline and what to do, in your language. |
| 7 | **📝 Real-form pre-fill** | Details are printed onto the **actual official form layout** (Sinhala/Tamil text shaped correctly) as a print-ready PDF. |

**Prototype scope:** 3 services end to end: **NIC replacement · birth certificate copy · business registration.**

### Google AI products used

| Product | Role |
|---|---|
| **Gemini Live API** (`gemini-3.8-live`) | Real-time speech-to-speech voice agent. Sinhala voice requires a 3.x Live model. |
| **Gemini Flash** | Chat agent: language/style detection, grounded answers, structured output |
| **Gemini vision** | Paper-to-knowledge, document check, letter explanation, form field detection |
| **Gemini embeddings** (`gemini-embedding-001`) | Search index over the knowledge base |
| **Google AI Studio** | API keys, prompt testing, rate-limit monitoring |
| **Google Antigravity** | Agent-first IDE used to build the project |

### Architecture

![Architecture diagram](docs/architecture.png)

```mermaid
flowchart TD
    WA["📱 WhatsApp call"] -->|WebRTC| PC
    PH["☎️ Phone call"] -->|Twilio Media Streams| PC
    WB["🌐 Web call button"] -->|WebRTC| PC
    PC["Pipecat voice pipeline"] <--> LIVE["🎙️ Gemini Live<br/>gemini-3.8-live"]

    WC["💬 Web chat"] --> CHAT
    WAC["💬 WhatsApp chat"] -->|Cloud API webhook| CHAT
    CHAT["Chat agent<br/>Gemini Flash<br/>1. detect language/style<br/>2. answer in same style"]

    LIVE -->|function calls| TOOLS
    CHAT --> TOOLS

    subgraph TOOLS["🧰 Shared tools (tools.py)"]
        T1[search_gov_kb]
        T2[check_documents]
        T3[explain_letter]
        T4[prefill_form]
    end

    T1 --> KB[("📚 Knowledge base<br/>chunks + Gemini embeddings<br/>+ source links")]
    T2 & T3 & T4 --> VIS["👁️ Gemini vision"]
    T4 --> PDF["PyMuPDF → pre-filled official form"]

    OFF["🏛️ Officer console<br/>snap notice / form"] --> VIS
    VIS -->|draft record| REV{"✅ Officer approves"} --> KB
```

### How each part works

- **Voice.** One **Pipecat** bot built on `GeminiLiveLLMService` serves three entry points:
  - `/whatsapp`: WhatsApp Cloud API calling, through `WhatsAppClient` and WebRTC
  - `/twilio` + `/ws`: phone calls through Twilio Media Streams
  - `/api/offer`: the website call button

  The voice agent calls the shared tools through **function calling**, because the Live API doesn't support File Search or structured output.
- **Chat.** It runs in two Gemini Flash steps:
  1. Detect language, script and style (Sinhala / Tamil / English / Singlish / Tanglish) and normalise the question.
  2. Answer from `search_gov_kb()` in the same language and style, with citations, returning `{answer, citations[], out_of_scope}`.
- **Knowledge base.** Hand-checked chunks per service, embedded with Gemini embeddings and stored in a small local store. **The same `search_gov_kb()` serves voice and chat**, so both always give the same answer.
- **Vision.** Gemini returns JSON with field values and bounding boxes. Validation checks catch errors: the NIC format, matching birth dates across documents, and expected fee formats. Anything uncertain is sent to the user or officer to check, never guessed.
- **Form pre-fill.** **PyMuPDF** `insert_htmlbox` with Noto Sans Sinhala/Tamil fonts shapes complex scripts correctly. Plain ReportLab breaks Sinhala and Tamil text.

### Other tools and services
Python + FastAPI · Pipecat · WhatsApp Cloud API · Twilio · React (web chat + call button) · PyMuPDF · ngrok / Cloudflare Tunnel + Cloudflare TURN · GitHub

### Running on free tiers

| Need | Free option |
|---|---|
| Gemini | AI Studio free tier (one project and key per member) + DevFest Gemini credits |
| WhatsApp | Meta developer app with a free **test number** (90 days). **User-started calls are free.** |
| Phone line | Twilio free trial (verified numbers only), moving to a local number for production |
| Hosting (demo) | Team laptop + ngrok/Cloudflare Tunnel + Cloudflare TURN (first 1,000 GB free) |
| Frontend | Firebase Hosting (Spark plan, free) |

> ⚠️ **Since 1 Oct 2026 WhatsApp charges for every bot reply**, so **web chat is the main chat channel** and WhatsApp chat is shown on the test number. WhatsApp **calls started by the user remain free**.

---

## 4. What's new

| Existing option | Limitation | HelaGov |
|---|---|---|
| gov.lk / department websites | Text-heavy; key info only on paper | Voice-first, built **from the paper itself** |
| 1919 hotline | Office hours, queues, nothing in writing afterwards | 24/7, any language, gives a checklist and a filled form |
| Generic chatbots | Can invent fees and documents | Answers **only** from approved official sources |
| India's Jugalbandi (WhatsApp bot) | Information only | Also **checks documents, explains letters, fills forms** |

**What makes it different:**
1. **You just call it.** It works on WhatsApp or a normal phone, in Sinhala or Tamil, for people who never use apps.
2. **Code-mixed chat** in Singlish and Tanglish, the way Sri Lankans actually type.
3. **Paper-to-knowledge.** Offices digitise and update service rules using only a phone camera, with officer approval.
4. **One brain, five channels.** Voice and chat share the same tools, so answers are always consistent.
5. **It goes beyond information.** It checks your documents, explains your letters and fills the real form.

HelaGov is designed to **complement** ICTA's planned citizen Super App and AI-enhanced 1919 service, not replace them.

---

## 5. Working prototype

### What works today
| Component | Status |
|---|---|
| Web call button → Gemini Live (si/ta/en) | 🔨 |
| WhatsApp voice call | 🔨 |
| Phone call (Twilio) | 🔨 |
| Web chat (si/ta/en/Singlish/Tanglish) | 🔨 |
| WhatsApp chat | 🔨 |
| Knowledge base: 3 services, with sources | 🔨 |
| Paper-to-knowledge + officer approval | 🔨 |
| Document readiness check | 🔨 |
| Explain my letter | 🔨 |
| Real-form pre-fill | 🔨 |

*(🔨 in progress · ✅ working · ⚠️ partial)*

### Language quality results
About 40 test queries, rated 1–5 by two native speakers per language on language match, naturalness, correctness, grounding, and refusing out-of-scope questions.

| Language | Channel | Correct intent | Avg. rating |
|---|---|---|---|
| Sinhala | voice / chat | _tbd_ | _tbd_ |
| Tamil | voice / chat | _tbd_ | _tbd_ |
| English | voice / chat | _tbd_ | _tbd_ |
| Singlish | chat | _tbd_ | _tbd_ |
| Tanglish | chat | _tbd_ | _tbd_ |

| Other check | Result |
|---|---|
| Sinhala/Tamil text-reading error rate on sample notices | _tbd_ |
| Form fields correct after review | _tbd_ |
| Time to a complete checklist: website/phone vs HelaGov | _tbd_ |

### Getting started

```bash
git clone https://github.com/Dayaleeswaran/helagov.git && cd helagov
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # add your keys (see below)
python server.py         # FastAPI + Pipecat
ngrok http 7860          # public HTTPS URL for the Meta/Twilio webhooks
```

`.env` variables (never commit this file):
```
GOOGLE_API_KEY=
WHATSAPP_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_APP_SECRET=
WHATSAPP_WEBHOOK_VERIFICATION_TOKEN=
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TURN_KEY_ID=
TURN_API_TOKEN=
```

### Repository structure
```
helagov/
├── server.py              # FastAPI app: /whatsapp, /twilio, /ws, /api/offer, /chat
├── voice/                 # Pipecat bot, Gemini Live config, system prompt   (Daya)
├── chat/                  # language detection, chat agent, WhatsApp webhook (Habi)
├── kb/                    # knowledge base, embeddings, search_gov_kb        (Sasi)
├── officer/               # paper-to-knowledge + review console              (Sasi)
├── vision/                # check_documents, explain_letter, prefill_form    (Paul)
├── tools.py               # ⭐ shared tool contract
├── web/                   # chat UI + call button
├── eval/                  # test queries, ratings, scripts                   (Habi)
├── data/                  # SAMPLE documents only, never real personal data
└── docs/                  # architecture.png, demo script, field notes
```

---

## 6. Team and responsibilities

All four parts connect through one shared **`tools.py` contract**, so each area can be built, tested and improved on its own.

```python
# tools.py: the shared contract (signatures only)
search_gov_kb(query: str, lang: str) -> {"answer_chunks": [...], "sources": [...], "found": bool}
check_documents(images: list, service_id: str) -> {"present": [...], "retake": [...], "missing": [...]}
explain_letter(image, lang: str) -> {"summary": str, "deadline": str, "action": str, "quote": str}
prefill_form(service_id: str, fields: dict) -> pdf_bytes
```

### 👤 Daya: Voice agent and infrastructure
- Pipecat voice bot on **Gemini Live**, with a trilingual system prompt tuned for elderly callers (simple, slow, patient)
- **WhatsApp calling**: Meta app, business number, calling settings, webhooks, `WhatsAppClient`
- **Phone line**: Twilio (later a local Sri Lankan number), Media Streams integration
- **Web call button**
- Connecting the voice agent to the shared tools through function calling
- Server, tunnels/TURN, deployment, secrets and token management, uptime and monitoring
- Call quality: session resumption, interruptions, latency
- **Owns:** "anyone can call HelaGov and get a correct answer in Sinhala, Tamil or English"

### 👤 Habi: Chat and language quality
- **Web chat** interface (with the call button embedded)
- Chat agent on **Gemini Flash**: language and style detection, then a grounded answer in the same style
- **Singlish and Tanglish** understanding and examples
- **WhatsApp chat**: text, voice notes and images (handed to the vision tools)
- **Language evaluation**: test sets across the five language styles, native-speaker ratings, tracking and fixing failures
- **Owns:** "every reply is correct, sourced, and in the user's own language and style"

### 👤 Sasi: Knowledge base and officer platform
- Collecting official service information from offices (notice boards, charters, blank forms) and from government websites, with sources and dates
- Knowledge base design, Gemini embeddings and `search_gov_kb()`
- **Paper-to-knowledge**: photo → Gemini draft → **officer review console** → publish
- Testing how well Sinhala/Tamil text is read from photos, and choosing the text-reading approach
- Keeping service data current, and relationships with partner offices
- **Owns:** "the information HelaGov gives is accurate, sourced and up to date"

### 👤 Paul: Vision features, privacy and product communication
- `check_documents()`: document readiness check (present / retake / missing)
- `explain_letter()`: plain-language explanation, deadline and required action
- `prefill_form()`: printing details onto the official form layout, with correct Sinhala/Tamil text
- **Privacy and security**: NIC validation and masking, no image storage, consent screens, PDPA alignment, sample data
- Product documentation, architecture diagram, demo video and presentations
- **Owns:** "citizens' documents are understood correctly and their data is protected"

### 🤝 Shared by the whole team
- Agreeing on and maintaining the `tools.py` contract
- User research: interviews with citizens (especially elderly and Tamil-speaking) and public officers
- Native-speaker review of Sinhala and Tamil output
- Code review and end-to-end testing of every channel

---

## 7. Responsible AI and what's next

### Risks and safeguards
| Risk | Safeguard |
|---|---|
| Wrong information | Answers only from approved sources, with citations · "not found → call 1919" · "verify at the office" note |
| Wrong data published by officers | Gemini only **drafts**; nothing goes live without officer approval; the source photo stays linked |
| Personal data | **Synthetic SAMPLE documents only** in the demo · NIC masked before upload · images not stored · minimal logs |
| Gemini free-tier data use | Free-tier inputs may be used by Google, so no real personal data is used. Production would use a paid tier / Vertex AI with a data processing agreement. |
| Sri Lanka PDPA | Designed in line with the Personal Data Protection Act No. 9 of 2022 (core duties in force from 1 Jan 2027) |
| Weaker Sinhala/Tamil/romanised understanding | Explicit language-detection step, native-speaker evaluation, failures tracked |
| Unclear photos and handwriting | Low-confidence fields are flagged for retake or manual entry, never guessed |
| Misuse / fake documents | The check covers presence and legibility only, **never authenticity** |

### What's next
1. Pilot with one Divisional Secretariat office.
2. A local Sri Lankan phone number (e.g. through a local telecom) and a production WhatsApp number.
3. Scale from 3 to 50+ services.
4. On-device Gemma for offline use and local masking of personal data.
5. Anonymised office insights (most-asked services, most-missing documents).

---

## 8. AI tools used to build it
- **Google Antigravity**: agent-first IDE
- **Google AI Studio**: prompts, keys, testing
- **Gemini API**: the product's AI core
- **Claude**: planning, research and README drafting
- _Add any others used_

---
<p align="center"><i>Access to public services should depend on nothing more than the ability to ask.</i></p>
