<a id="top"></a>

# Sahaya — Public services, made simple.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/sahaya-hero-static.png">
  <img src="assets/sahaya-hero.gif" alt="Sahaya. The Sri Lankan island, an open doorway and welcoming hands, surrounded by orbiting conversation signals. Ask before you go. Leave home ready." width="100%">
</picture>

<p align="center">
  <img src="assets/badge-languages.svg" alt="Voice: Sinhala, Tamil and English" height="29">
  <img src="assets/badge-channels.svg" alt="Planned channels: call, chat and web" height="29">
  <img src="assets/badge-ai.svg" alt="AI: Google Gemini" height="29">
  <img src="assets/badge-scope.svg" alt="Pilot scope: three services" height="29">
  <img src="assets/badge-status.svg" alt="Status: in development" height="29">
</p>

<p align="center">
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
> **Prototype in development.** This checkout contains project documentation and README artwork. Application source, a public demo and evaluation results are not included here. The features below describe the intended prototype.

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
      <p>Use the website or WhatsApp. Type in your own script, Singlish or Tanglish, and receive an answer with source references.</p>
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
        CALL["WhatsApp call · Phone · Web call"]
        TEXT["Web chat · WhatsApp chat"]
    end
    CALL --> VOICE["Pipecat + Gemini Live<br/>Voice conversation"]
    TEXT --> CHAT["Gemini Flash<br/>Language-aware chat"]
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

*Proposed architecture. Provider access, language quality and channel integrations still require implementation and validation.*

<details>
<summary><b>Engineering notes — behind the conversation</b></summary>

| Layer | Planned approach |
|:---|:---|
| Voice | Pipecat connects Gemini Live to WhatsApp calling, Twilio Media Streams and a web call button. |
| Chat | Gemini Flash detects language/style, calls retrieval and returns an answer with citations and an out-of-scope flag. |
| Knowledge | Reviewed records and document chunks, indexed with Gemini embeddings and linked to their sources. |
| Vision | Structured extraction from sample notices, letters and documents; uncertain fields go to a person for review. |
| Forms | PyMuPDF places reviewed values on the official form, with fonts supporting Sinhala and Tamil shaping. |
| Web and API | React for the proposed citizen interface; Python and FastAPI for service endpoints. |

Exact model IDs, language coverage, provider limits and hosting choices should be checked during implementation. They are not pinned by this documentation.

</details>

<a id="project-status"></a>

## 05 / What exists, what comes next

| Workstream | Evidence in this checkout | Next milestone |
|:---|:---|:---|
| Product definition | Scope, features and architecture documented | Validate requirements with an office and citizens. |
| Brand and documentation | Supplied logo, animated intro and README assets | Review the story and accessibility with the team. |
| Voice and chat | Planned; application source absent | Complete one source-grounded conversation. |
| Knowledge and officer console | Planned; service dataset absent | Approve records for three pilot services. |
| Document and form tools | Planned; implementation absent | Produce a reviewed PDF using synthetic documents. |
| Evaluation | No results supplied | Run native-speaker and task-completion evaluations. |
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

Also check document-reading errors, form-field accuracy after review, readiness-check usefulness and time to a complete checklist. Publish results and failure cases once the prototype can be tested; no scores are available yet.

</details>

<a id="getting-started"></a>

## 06 / Explore this checkout

Start with this README, the [supplied logo](Sahaya_%20Hands%20guiding%20Sri%20Lankan%20access.png) and the [artwork generator](assets/_build/readme_brand.py). Earlier concept drafts remain in [root 1.md](root%201.md) and [root 2.md](root%202.md), under the former HelaGov name.

```text
HelaGov/
├── README.md                       Project story, scope and architecture
├── Sahaya_ Hands guiding ...png     Supplied Sahaya brand reference
├── HelaGov civic gateway logo.png   Earlier brand reference
├── root 1.md / root 2.md            Earlier concept drafts
└── assets/
    ├── sahaya-hero.gif              Animated introduction
    ├── sahaya-hero-static.png       Static / reduced-motion alternative
    ├── badge-*.svg                 Local two-part badges
    ├── sahaya-journey.svg           Ask → prepare → visit illustration
    └── _build/readme_brand.py       Reproducible artwork source
```

<details>
<summary><b>Rebuild the README artwork</b></summary>

Use Python 3.10+ with `fonttools`, `Pillow` and `PyMuPDF`:

```bash
python -m pip install fonttools Pillow PyMuPDF
python assets/_build/readme_brand.py
```

The builder uses the supplied logo unchanged, outlines the banner text and renders a six-second GIF. It defaults to Georgia Bold and Segoe UI on Windows. Elsewhere, set `SAHAYA_SERIF_FONT` and `SAHAYA_SANS_FONT` to suitable local font files. Font licences apply when choosing replacements.

The README selects a static image for reduced-motion viewers. A [direct static version](assets/sahaya-hero-static.png) is also available for renderers that do not honour that preference.

</details>

<details>
<summary><b>Application handoff — proposed layout and configuration</b></summary>

This is the intended implementation layout, rather than files present in this checkout:

```text
server.py        FastAPI entry point and channel endpoints
voice/           Pipecat pipeline and voice-agent configuration
chat/            Language detection, chat agent and WhatsApp webhook
kb/              Reviewed records, embeddings and retrieval
officer/         Paper ingestion and approval console
vision/          Document checks, letter explanation and form pre-fill
tools.py         Shared functions used by voice and chat
web/             Citizen chat and call interface
eval/            Test prompts and native-speaker evaluations
data/            Synthetic sample documents only
```

Planned configuration includes `GOOGLE_API_KEY`, WhatsApp credentials and webhook verification, Twilio credentials and TURN configuration. Final variable names and launch commands belong with the implementation. Keep secrets out of source control.

There is no `server.py`, dependency manifest or application test suite here, so runnable application setup is not available yet.

</details>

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
  <a href="#top">Back to the beginning ↑</a> · <a href="assets/sahaya-hero-static.png">View the intro without motion</a>
</p>
