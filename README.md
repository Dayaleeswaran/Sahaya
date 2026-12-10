<a id="top"></a>

# Sahaya — Public services, made simple.

<img src="assets/sahaya-hero.svg" alt="Sahaya. The logo assembles inside an arched doorway: the island and its path rise, two hands close around it and three speech-bubble leaves sprout. Each letter of Sahaya is spoken out of a bubble and flies into the wordmark. Ask before you go. Leave home ready." width="100%">

<p align="center">
  <img src="assets/badge-languages.svg" alt="Voice: Sinhala, Tamil and English" height="29">
  <img src="assets/badge-channels.svg" alt="Planned channels: call, chat and web" height="29">
  <img src="assets/badge-ai.svg" alt="AI: Google Gemini" height="29">
  <img src="assets/badge-scope.svg" alt="Pilot scope: three services" height="29">
  <img src="assets/badge-status.svg" alt="Status: in development" height="29">
</p>

<p align="center">
  <a href="https://t.me/Sahaya_lk"><b>Chat on Telegram (@Sahaya_lk)</b></a> ·
  <a href="#why-sahaya"><b>The problem</b></a> ·
  <a href="#meet-sahaya"><b>The experience</b></a> ·
  <a href="#capabilities"><b>Capabilities</b></a> ·
  <a href="#architecture"><b>Architecture</b></a> ·
  <a href="#project-status"><b>Project status</b></a> ·
  <a href="#getting-started"><b>Get started</b></a> ·
  <a href="#the-team"><b>The team</b></a>
</p>

### A government service should begin with a conversation.

Replacing an NIC, requesting a birth certificate or registering a business can mean finding the right office, understanding unfamiliar instructions and discovering a missing document at the counter. For someone travelling from a village, that missing page can cost another day's journey.

**Sahaya is a voice-first AI assistant designed to help Sri Lankan citizens prepare before they leave home.** Call and speak in **Sinhala, Tamil or English**. Chat in those languages, **Singlish or Tanglish**. Show a document, ask what a letter means, and get help preparing the actual official form.

The aim is simple: **a clearer answer, the right papers, fewer avoidable trips.**

> [!NOTE]
> **Prototype in development.** Sahaya supports chat, calls, and [document tools](sahaya-api/README.md#document-tools) on the web, WhatsApp, and Telegram. Officers review and approve the service records in the [officer console](sahaya-api/README.md#officer-console).

<img src="assets/sahaya-journey.svg" alt="Ask naturally, prepare with clarity, and visit with confidence. A question becomes a checklist, source references and help with the official form." width="100%">

<a id="why-sahaya"></a>

## 01 / The distance between a question and a counter

Public-service information can be scattered across notice boards, PDFs, circulars and conversations. Sahaya starts with people who find that system hardest to navigate: elderly callers, citizens with limited digital confidence, rural families and people seeking help in their own language.

| Where the journey breaks | What Sahaya is designed to change |
|:---|:---|
| The full checklist appears only at the office | Explain documents and steps before the journey. |
| Information is in an unfamiliar language | Offer Sinhala, Tamil and English voice, plus code-mixed chat. |
| A portal assumes confidence with apps | Let a citizen begin by making a call. |
| An official letter hides the next action | Explain its meaning, stated dates and requested action. |
| Missing papers or form errors mean another trip | Check document readiness and help prepare the official form. |
| An updated rule is still on a notice board | Let an officer photograph, review and approve a service record. |

**First three service journeys:** NIC replacement · birth certificate copy · business registration.

<a id="meet-sahaya"></a>

## 02 / Meet people where they already are

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>01 &nbsp; Call it</h3>
      <p>A WhatsApp call, a phone call or the website's call button. Ask naturally and hear an answer in your language.</p>
      <p><sub>VOICE · SINHALA / TAMIL / ENGLISH</sub></p>
    </td>
    <td width="33%" valign="top">
      <h3>02 &nbsp; Chat with it</h3>
      <p>Use the website or <a href="https://t.me/Sahaya_lk">chat with @Sahaya_lk on Telegram</a>. Type in your own script, Singlish or Tanglish, and receive an answer with source references.</p>
      <p><sub>TEXT · YOUR LANGUAGE, YOUR STYLE</sub></p>
    </td>
    <td width="33%" valign="top">
      <h3>03 &nbsp; Show it</h3>
      <p>Share a sample document or letter. Find out what is readable, what is missing and what needs review before printing.</p>
      <p><sub>DOCUMENTS · CLARITY BEFORE THE COUNTER</sub></p>
    </td>
  </tr>
</table>

### One question. More than one way to ask.

| Language or style | Example: replacing a lost NIC |
|:---|:---|
| Sinhala | මගේ හැඳුනුම්පත නැති වුණා. මොකද කරන්න ඕනේ? |
| Tamil | எனது அடையாள அட்டை தொலைந்துவிட்டது. நான் என்ன செய்ய வேண்டும்? |
| English | I lost my NIC. What should I do? |
| Singlish | Mage NIC eka nathi una. Mokada karanna one? |
| Tanglish | Enoda NIC tholainjiduchu. Enna seiyanum? |

These are illustrative prompts for native-speaker review. The intended answer follows the user's language and style, cites approved information and makes uncertainty visible.

<a id="capabilities"></a>

## 03 / From an answer to something you can act on

| Capability | What the citizen or officer receives |
|:---|:---|
| **Trilingual conversation** | Spoken guidance in Sinhala, Tamil or English through the planned voice channels. |
| **Code-mixed chat** | Answers that follow the user's language, script and conversational style. |
| **Source-grounded guidance** | Requirements and steps from an officer-approved knowledge base, with source references. |
| **Document readiness** | A **present / retake / missing** checklist covering readiness and legibility. This does not authenticate documents. |
| **Explain my letter** | A plain-language explanation of the letter, any stated deadline and the next action. |
| **Official-form pre-fill** | A print-ready PDF in the actual form layout, with Sinhala and Tamil shaping and a review step. |
| **Paper-to-knowledge** | An officer photographs a notice or form, reviews an AI-drafted record and approves it before publication. |

**The design principle:** voice and chat use the same records and shared tools. Channel changes should not change the underlying requirements a citizen is given.

<a id="architecture"></a>

## 04 / Many ways in. One source of service information.

```mermaid
flowchart TB
    subgraph ENTRY["CITIZEN CHANNELS"]
        CALL["Web call · WhatsApp call · Telegram call"]
        TEXT["Web chat · WhatsApp chat · Telegram chat and voice notes"]
    end
    subgraph API["SAHAYA FASTAPI SERVICE"]
        VOICE["Pipecat + Gemini Live<br/>Voice conversation"]
        CHAT["Gemini Flash<br/>Language-aware chat"]
    end
    CALL --> VOICE
    TEXT --> CHAT
    VOICE --> TOOLS
    CHAT --> TOOLS
    subgraph TOOLS["SHARED TOOL CONTRACT"]
        SEARCH["search_gov_kb"]
        CHECK["check_documents"]
        EXPLAIN["explain_letter"]
        FORM["prefill_form"]
    end
    SEARCH --> KB[("Approved service knowledge<br/>Records · embeddings · sources")]
    CHECK --> VISION["Gemini vision"]
    EXPLAIN --> VISION
    FORM --> VISION
    FORM --> PDF["PyMuPDF + Sinhala / Tamil fonts<br/>Reviewable, print-ready form"]
    OFFICER["Officer photographs a notice"] --> DRAFT["Gemini drafts a service record"]
    DRAFT --> REVIEW{"Officer reviews and approves"}
    REVIEW --> KB
    classDef entry fill:#123d32,stroke:#6aab8c,color:#fff4de
    classDef ai fill:#3b3020,stroke:#dfb75f,color:#fff4de
    classDef data fill:#30212a,stroke:#bd7f8d,color:#fff4de
    class CALL,TEXT,OFFICER entry
    class VOICE,CHAT,VISION,DRAFT ai
    class KB,PDF,REVIEW data
```

*The web API and the Telegram, WhatsApp, and Twilio services run independently and share the chat, voice, and knowledge code.*

<details>
<summary><b>Engineering notes — behind the conversation</b></summary>

| Layer | Approach |
|:---|:---|
| Voice | Pipecat connects Gemini Live to website, WhatsApp, Telegram, and Twilio calls. |
| Chat | Gemini Flash follows the user's language and style and retrieves official service records. |
| Knowledge | Reviewed records are indexed with Gemini embeddings and linked to their sources. |
| Vision | Shared image uploads support document readiness and letter explanations in the web, Telegram, and WhatsApp assistants. |
| Forms | Sahaya sends official form links and prepares NIC PDFs. A configured template produces a filled form, while a missing template produces a labelled review sheet. |
| Web and API | React provides the website interface. FastAPI hosts the API and can serve the built site. |

Exact model IDs, language coverage, provider limits and hosting choices should be checked during implementation. They are not pinned by this documentation.

</details>

<a id="project-status"></a>

## 05 / What exists, what comes next

| Workstream | Evidence in this checkout | Next milestone |
|:---|:---|:---|
| Product definition | Scope, features and architecture documented | Validate requirements with an office and citizens. |
| Brand and documentation | Supplied logo, animated intro and README assets | Review the story and accessibility with the team. |
| Voice and chat | React chat and calls with optional WhatsApp and Telegram integrations | Validate each channel with real conversations. |
| Knowledge and officer console | Source-linked service records with semantic and keyword search; an [officer console](sahaya-api/README.md#officer-console) to review, edit, draft from a notice and approve them | Validate the review workflow with an officer. |
| Document and form tools | Document checks, letter explanations, and NIC PDF preparation on all three channels | Validate the flows with synthetic images and the installed official templates. |
| Evaluation | [Automatic checks](sahaya-api/eval/README.md) on 40 questions in five languages; native-speaker ratings not yet collected | Collect native-speaker ratings and task-completion results. |
| Public demo | No published URL supplied | Record a working walkthrough. |

### The first demonstration we want to earn

1. A citizen asks about a lost NIC in their preferred language.
2. Sahaya retrieves an approved record and explains the checklist with sources.
3. The citizen shares synthetic sample papers and receives a readiness check.
4. Sahaya prepares the official form; the citizen reviews the extracted details.
5. An officer photographs an updated notice, approves the record and confirms the new guidance is retrievable.

Success means useful, grounded guidance and a reviewable form. Fewer trips and better completion rates remain outcomes to measure.

<details>
<summary><b>Evaluation plan</b></summary>

Use around 40 representative prompts spanning Sinhala, Tamil, English, Singlish and Tanglish. Have two native speakers per language rate language match, naturalness, correctness, grounding and handling of out-of-scope questions.

Also check document-reading errors, form-field accuracy after review, readiness-check usefulness and time to a complete checklist.

**Automatic results so far** (December 2026, chat answers as on Telegram and WhatsApp, [how to run](sahaya-api/eval/README.md)):

| Check | Result |
|:---|:---|
| Answers passing every check | 35 of 40 |
| Reply in the language and script of the question | 40 of 40 |
| Official source and approval line when a record was used | 26 of 26 |
| No source or approval line when no record was used | 12 of 12 |
| Service answers laid out in short sections | 25 of 26 |
| Median reply time | about 6 seconds |

Four of the other five answers asked which situation applies (for example a new or a lost passport, or a first or renewed driving licence) instead of answering straight away. The fifth, a Tamil company-registration answer, has one step written as a single 314-character sentence.

These checks found and led to fixes for:

- a reply that cited a made-up source with an approval line;
- an approval line written partly in another script;
- internal record IDs shown to citizens;
- a vague question ("a problem with my identity card") answered as a damaged card instead of asking which situation applies;
- long, unstructured answers with headings in a different order each time and 150-character links.

Native-speaker ratings are not collected yet.

</details>

<a id="getting-started"></a>

## 06 / Explore this checkout

Sahaya runs locally with Python and pnpm.

```text
Sahaya/
├── README.md                    Project story, scope and architecture
├── assets/
│   ├── sahaya-hero.svg          Animated introduction (reduced-motion aware)
│   ├── badge-*.svg              Two-part badges
│   └── sahaya-journey.svg       Ask → prepare → visit illustration
├── sahaya-web/                  React landing page and chat and call interface
│   ├── src/features/            Assistant components and browser call handling
│   ├── public/frames/           Gate animation frames
│   └── scripts/make_frames.py   Rebuilds the frames from the source video
└── sahaya-api/                  FastAPI entry point and shared Python services
    ├── app/                    API routes, channel adapters, and assistant services
    └── logs/                   Local rotating logs, created at startup
```

- [API and channel setup](sahaya-api/README.md) covers Python, Google AI credentials, and the independent commands for the web API, Telegram, WhatsApp, and Twilio.
- [Web setup](sahaya-web/README.md) covers pnpm, Vite environment settings, using the assistant, and serving the production build.
- [Docker deployment](deploy/README.md) covers hosting the web app and optional channels on one public HTTPS endpoint.

The source video is stored separately. To rebuild the frames, place it at `Video/Camera_gliding_through_golden_gate_67c3ae6a_1080p.mp4` and run `python sahaya-web/scripts/make_frames.py` from the repository root. This requires `numpy`, `opencv-python-headless`, `Pillow`, and `ffmpeg` on the PATH.

<a id="responsible-design"></a>

## 07 / Trust is part of the service

These are prototype requirements to implement and verify:

| Commitment | Intended behaviour |
|:---|:---|
| **Show where an answer came from** | Cite approved records. Avoid inventing requirements, fees or deadlines. |
| **Make uncertainty actionable** | Say when information is missing and refer to the responsible office or an appropriate official channel. |
| **Keep a person in the publishing loop** | Require officer approval before extracted records enter the knowledge base. |
| **Use synthetic documents for the demo** | Avoid real NICs and personal letters; implement masking, minimal logging and a retention policy before real-world use. |
| **Let the citizen review the form** | Flag uncertain fields and keep submission decisions with the citizen. |
| **Test each language with its speakers** | Evaluate speech, native scripts and code-mixed chat separately; publish limitations. |
| **Check provider and legal requirements** | Review data-use terms, telecom requirements and applicable privacy obligations before a production pilot. |

Sahaya is designed as an assistance layer. Official departments remain responsible for service decisions and final requirements.

**Beyond the prototype:** pilot with one Divisional Secretariat office → validate a local calling channel → expand service coverage → explore local masking and offline assistance → consider privacy-preserving service insights.

<a id="the-team"></a>

## 08 / Built around a shared purpose

| Daya | Habi | Sasi | Paul |
|:---|:---|:---|:---|
| Voice pipeline | Chat and evaluation | Knowledge and officer workflow | Vision and forms |

**Track 1 · Government Digitalisation**<br>
Origin: DevFest 2026 — *Build something real with Google AI*.

Planned product stack: Google Gemini, Python, FastAPI, Pipecat, React and PyMuPDF, with WhatsApp and Twilio integrations. The project notes also identify Google Antigravity, Google AI Studio and Claude as development tools. This README redesign was prepared with Codex.

---

<p align="center">
  <b>Access to public services should begin with the ability to ask.</b><br>
  <sub>Sahaya · Public services, made simple.</sub><br><br>
  <a href="#top">Back to the beginning ↑</a>
</p>
