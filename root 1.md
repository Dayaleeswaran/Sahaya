# HelaGov 🇱🇰
### Your trilingual AI helper for Sri Lankan government services, built on Gemini

> **Ask it, show it, and leave home ready.** Ask in Sinhala, Tamil or English (even Singlish or Tanglish) and HelaGov tells you exactly what to bring and what it officially costs. It checks your documents, explains confusing government letters, and pre-fills the real form, so **one trip is enough**.

<p align="center">
  🎬 <b><a href="#">Demo video (≤3 min)</a></b> &nbsp;·&nbsp; 🌐 <b><a href="#">Live link</a></b> &nbsp;·&nbsp; 💻 <b><a href="#">Code</a></b>
  <br/><i>(links added at submission)</i>
</p>

<!-- Replace with a GIF of the demo flow -->
<!-- ![HelaGov demo](docs/demo.gif) -->

---

## 1. Overview

| | |
|---|---|
| **Project name** | HelaGov |
| **One-line pitch** | A voice-first, trilingual Gemini assistant that helps citizens get government services right on the first trip, and helps offices keep service information up to date straight from paper. |
| **Track** | Track 1: Government Digitalisation (public services · forms and records · citizen information) |
| **Team** | Daya · Habi · Sasi · Paul |
| **Hackathon** | DevFest 2026: *Build something real with Google AI* |

---

## 2. Problem and impact

### The problem and who it affects

Routine government services such as replacing a National Identity Card, getting a copy of a birth certificate or registering a small business often take **more than one trip**. The reasons are almost always avoidable:

| Barrier | What happens in practice |
|---|---|
| **Information gap** | People only learn the full document list at the counter. A missing Grama Niladhari letter means coming back another day. |
| **Language** | Information is split across Sinhala-first notices, English web pages and PDFs. Tamil speakers often receive letters and notices they can't fully read. |
| **Information lives on paper** | Requirements, fees and forms are often only on office notice boards, circulars and printed forms, so they're invisible until you're already there. |
| **Hard-to-understand letters** | Official letters use formal administrative language that many citizens can't follow, even in their own language, so deadlines get missed. |
| **Paperwork errors** | Hand-filled forms carry mistakes (wrong NIC digits, mismatched names) that get applications rejected. |
| **Digital literacy** | Elderly and less tech-savvy citizens can't use form-heavy portals, but almost everyone can *speak* a question or *take a photo*. |

**Who is affected:**
- **Rural citizens**, for whom every failed trip costs transport and a day's wages
- **Tamil-speaking citizens**, who are served by Sinhala- or English-dominant channels
- **Elderly and low-literacy citizens**, who can talk but can't navigate portals
- **Divisional Secretariat (DS) and Grama Niladhari (GN) officers**, who answer the same questions all day, turn away incomplete files, and have no easy way to publish updated rules

### What we heard on the ground

> 🗣️ *Field research in progress: the team is visiting local DS/GN offices and interviewing 5–10 citizens and at least one officer. Real quotes and numbers will replace this note.*

| Finding | Result |
|---|---|
| People who needed more than one trip for their last government service | _x / n_ |
| Most common reason for a failed trip | _tbd_ |
| Services whose requirements were only available on paper at the office | _x / 3_ |
| Officer feedback on HelaGov | _quote_ |

### Impact in our track

The Track 1 judges look for time, trips or confusion saved, a service that works for everyone, realistic adoption, and careful handling of personal data. HelaGov targets each of these:

| Track 1 asks for… | How HelaGov delivers | How we measure it |
|---|---|---|
| **Saves citizens time, trips or confusion** | Complete checklist + document check + pre-filled form *before* leaving home | Timed test: minutes to get a complete, correct checklist **with HelaGov vs. websites/phone** |
| **Works for Sinhala and Tamil speakers** | Voice and text in Sinhala, Tamil, English, and code-mixed Singlish/Tanglish | Language quality table (see [§5](#language-quality-results)) |
| **Works for non-tech-savvy users** | Voice-first, photo-based, large-text UI | Task completion by older users without help |
| **Could realistically be adopted by a public office** | Paper-to-knowledge: offices update service info **with just a phone camera**, no new IT system needed | Officer feedback from our office visits |
| **Handles personal data carefully** | NIC masked in the browser, nothing stored, review-before-download | See [§6](#6-responsible-ai-and-whats-next) |

---

## 3. Solution and Google AI

### What we built

HelaGov has a **citizen side** and an **officer side**.

```
CITIZEN                                                          OFFICER
🎙️ Ask      →  📋 Know        →  📸 Check     →  📝 Fill          📷 Snap notice  →  🤖 Draft  →  ✅ Approve
voice/text     docs, fees,       photograph      real form,         circular,         service      officer
si / ta / en   steps, office     your docs,      pre-filled,        fee notice,       record       reviews,
               (with sources)    AI flags gaps   print-ready        blank form        + form       publishes
                                                                                      template
                    ✉️ Explain my letter: photograph any government letter and understand it
```

### Features

| # | Feature | What it does |
|---|---|---|
| 1 | **🎙️ Trilingual voice Q&A** | Ask naturally by voice or text in Sinhala, Tamil, English or code-mixed language. Answers come back in the same language, **grounded only in official sources, with the source shown**. |
| 2 | **📸 Document readiness check** | Photograph the documents you have. Gemini identifies each one (NIC, birth certificate, GN letter, photos), ticks it off the checklist, and warns you *before* the trip: "GN certified letter missing" or "NIC photo page is blurred". |
| 3 | **📝 Real-form pre-fill** | Details from the conversation and your document photos are printed onto an **exact copy of the official paper form**. You review every field, then download a print-ready PDF. |
| 4 | **✉️ Explain my letter** ⭐ | Photograph a government letter or notice, in any of the three languages. HelaGov explains in **your** language what it says, **the deadline**, and **what to do next**, and links to the matching service if action is needed. |
| 5 | **🏛️ Paper-to-knowledge for officers** ⭐ | An officer photographs a notice board, citizen's charter, circular or blank form. Gemini drafts a structured service record (documents, fees, steps, processing time) or a fillable form template. **The officer reviews and publishes it**, keeping HelaGov current with nothing more than a phone. |

⭐ = new compared to typical civic chatbots

**Prototype scope:** 3 hero services, done end to end:
1. NIC replacement (lost / damaged)
2. Birth certificate copy
3. Small business registration

### Google AI products used

| Product | Used for |
|---|---|
| **Gemini API** (Google AI Studio) | Core reasoning, language and intent understanding, answer generation |
| **Gemini multimodal (vision)** | Document check, letter explanation, field extraction, paper-to-knowledge digitisation |
| **Gemini native audio understanding** | Sinhala and Tamil voice input, without a separate speech-to-text service |
| **Gemini File Search / grounding over official documents** | Retrieval over official notices, charters and forms, with citations |
| **Agent Development Kit (ADK)** | Agent orchestration and tool calling |
| **Google Antigravity** | Agent-first IDE used to build the project |
| **Cloud Run** | Hosting the backend for the live link |

### How we use Google AI

**Gemini does the real work at every step:**

- **Understanding people.** Gemini takes Sinhala and Tamil voice notes as audio directly, plus code-mixed text like *"mage ID eka naethi una, aluth ekak ganna mokada karanna one?"*, and returns structured output: `{intent, service_id, language, missing_info}`.
- **Grounded answers.** Requirements and fees are retrieved from our official-source knowledge base (File Search over the digitised notices and forms). Gemini may **only** state facts that come back from retrieval or tools, and every answer cites its source photo or document. If nothing is found, it says so and points to the 1919 Government Information Centre.
- **Seeing documents.** Gemini vision classifies each photographed document, checks it is legible, and extracts the fields needed for the form.
- **Reading letters.** Gemini vision reads the letter, identifies the issuing office, purpose, deadline and required action, and rewrites it in plain language in the user's chosen language.
- **Digitising paper.** Gemini turns photos of notice boards and circulars into structured service records, and finds field positions on scanned blank forms so we can print onto the real layout.
- **Agentic flow (ADK).** One HelaGov agent decides which tool to call:
  `search_service()` · `get_requirements()` · `verify_documents()` · `explain_letter()` · `fill_form()` · `draft_service_record()`

### Architecture

![Architecture diagram](docs/architecture.png)
<sub>(PNG export of the diagram below, for the submission)</sub>

```mermaid
flowchart TD
    C["👤 Citizen<br/>voice · text · photos<br/>Sinhala / Tamil / English"] --> FE
    O["🏛️ Officer<br/>photos of notices,<br/>circulars, blank forms"] --> OFE

    subgraph WEB["Frontend: React (mobile-first)"]
        FE["Citizen app<br/>chat · voice · camera · checklist · form review"]
        OFE["Officer console<br/>snap · review draft · publish"]
    end

    FE --> MASK["🔒 In-browser NIC masking"]
    MASK --> API
    OFE --> API
    API["Backend: FastAPI on Cloud Run"] <--> AGENT

    subgraph AGENT["HelaGov Agent (Google ADK + Gemini)"]
        G["🧠 Gemini<br/>audio · vision · reasoning<br/>structured output"]
        T1[search_service]
        T2[get_requirements]
        T3[verify_documents]
        T4[explain_letter]
        T5[fill_form]
        T6[draft_service_record]
        G --> T1 & T2 & T3 & T4 & T5 & T6
    end

    T1 & T2 --> KB[("📚 Official-source knowledge base<br/>Gemini File Search + Firestore<br/>service records · source photos")]
    T6 -->|draft| REVIEW{"✅ Officer approves?"}
    REVIEW -->|yes| KB
    T5 --> FORMS[("📝 Form templates<br/>scanned official layouts")] --> PDF[Pre-filled PDF]
```

### Other tools and services

React + Vite + Tailwind CSS · Python + FastAPI · Firebase Firestore · PDF generation (`reportlab` / `pypdf`) · GitHub

---

## 4. What's new

| Existing option | Limitation | HelaGov |
|---|---|---|
| Government websites | Text-heavy, often English-first, much information missing because it only exists on paper | Conversational, voice-first, trilingual, built **from the paper itself** |
| 1919 hotline | Office hours, queues, nothing in writing afterwards | 24/7, gives a checklist and a filled form |
| Generic chatbots | Can confidently invent wrong fees or documents | Answers **only** from official sources, with citations |
| Everything above | Stops at information | **Checks your documents**, **explains your letters**, **fills the real form** |

**What makes it different:**
1. **Paper-to-knowledge.** Most civic AI assumes the data is already digital. In Sri Lanka it often isn't. HelaGov gives offices a camera-only way to digitise and update service rules, with officer approval.
2. **Explain my letter.** It meets citizens at the moment of confusion, a letter in hand, rather than waiting for them to search.
3. **Catches problems before the trip.** The document check finds the missing paper at home, not at the counter.
4. **Prints onto the real form.** It fills the official layout offices already accept, rather than inventing a new one.
5. **Code-mixed language.** It understands Singlish and Tanglish, which is how people actually speak.

---

## 5. Working prototype

### What works today

| Component | Status |
|---|---|
| Trilingual text Q&A, grounded with sources | 🔨 In progress |
| Sinhala / Tamil voice input (Gemini audio) | 🔨 In progress |
| Document readiness check | 🔨 In progress |
| Explain my letter | 🔨 In progress |
| Real-form pre-fill (3 forms) | 🔨 In progress |
| Officer paper-to-knowledge with review | 🔨 In progress |
| Knowledge base: 3 hero services from field-collected sources | 🔨 In progress |

*(Update to ✅ / ⚠️ before submission. Only claim what the demo video shows.)*

### Language quality results

Tested on a fixed set of real-style queries, scored by native speakers in the team. The scripts and test sets are in [`eval/`](eval/).

| Language | Test queries | Intent accuracy | Answer quality (1–5, native speaker) |
|---|---|---|---|
| Sinhala | 30 | _tbd_ | _tbd_ |
| Tamil | 30 | _tbd_ | _tbd_ |
| English | 30 | _tbd_ | _tbd_ |
| Code-mixed (Singlish / Tanglish) | 30 | _tbd_ | _tbd_ |

| Other checks | Result |
|---|---|
| Checklist matches the official requirement (3 services) | _tbd_ |
| Form fields correct after extraction + review (sample documents) | _tbd_ |
| Letter explanations rated correct and clear (sample letters) | _tbd_ |
| Time to a complete checklist: websites/phone vs. HelaGov | _x min vs. y sec_ |

### Demo video · Code · Live link
- 🎬 Demo video: _link_
- 💻 Repository: _link_
- 🌐 Live link: _link (Cloud Run)_

### Getting started

```bash
git clone https://github.com/<your-org>/helagov.git && cd helagov

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add GEMINI_API_KEY from Google AI Studio
uvicorn main:app --reload

# Frontend
cd ../frontend
npm install && npm run dev
```

```
helagov/
├── backend/
│   ├── agent/        # ADK agent + system instructions
│   ├── tools/        # search_service, verify_documents, explain_letter, fill_form, draft_service_record
│   └── data/         # source photos, service records, form templates (3 hero services)
├── frontend/         # citizen app + officer console
├── eval/             # language test sets, scoring scripts, results
└── docs/             # architecture.png, demo script, field research notes
```

---

## 6. Responsible AI and what's next

### Risks and safeguards

| Risk | Safeguard |
|---|---|
| **Wrong information** | Answers only from retrieved official sources, each with a citation. "Not found, call 1919" fallback. A "verify at the office" note on every answer. |
| **Wrong data published by officers** | Paper-to-knowledge only *drafts* records. **Nothing goes live without officer approval**, and the source photo stays linked. |
| **Personal data (NIC, address, photos)** | NIC number masked in the browser before upload. Images processed in-session and **not stored**. No accounts. Forms generated for download only. Data minimisation follows Sri Lanka's **Personal Data Protection Act No. 9 of 2022**. |
| **Citizen data used for model training** | Production deployment on Vertex AI / paid tier, where data is not used for training. |
| **Misreading a letter** | Explanations quote the key line (deadline, amount) from the original so the user can check it, and advise contacting the issuing office for anything legal. |
| **Poorer quality in Tamil or code-mixed input** | Equal-size test sets per language, scored by native speakers. Failures are tracked and fixed. |
| **Misuse** (bypassing procedures, fake documents) | The document check confirms only presence and legibility, **never authenticity**. Requests to bypass procedures are refused. |
| **Handwriting and poor photos** | Low-confidence extractions are flagged for manual entry instead of guessed. |

### What's next

1. **Pilot with one DS office.** Officers use paper-to-knowledge to keep their own services current.
2. **Scale** from 3 to 50+ services across districts.
3. **WhatsApp channel**, where most citizens, including older users, already are.
4. **Real-time voice** with the Gemini Live API for a phone-call-like experience.
5. **On-device Gemma** for offline answers and local redaction of personal data.
6. **Office insights.** Anonymised trends (most-asked services, most-missing documents) to help offices plan.
7. **Visit planner** using real queue data contributed by offices.

---

## 7. Bonus points

| | |
|---|---|
| Claimed the Gemini credits from Google? | _Yes / No: attach proof_ |
| Used Google Antigravity to build it? | _Yes / No: attach screenshot_ |

## 8. How we built it: AI tools used

- **Google Antigravity**: agent-first IDE used to build the project
- **Google AI Studio**: prompt design, testing, API keys
- **Gemini API**: the product's AI core
- _Add any other AI coding assistants used_

---

<p align="center"><i>Access to public services should depend on nothing more than the ability to ask.</i></p>
