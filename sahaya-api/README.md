# Sahaya API and channels

The web API, Telegram, WhatsApp, and Twilio are independent FastAPI processes. They use the same Python chat, voice, knowledge base, and document code.

## Run locally

From `sahaya-api` in PowerShell, create a virtual environment and install the Python dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux, activate it with `source .venv/bin/activate`. If PowerShell blocks activation, replace `python` in the commands below with `.\.venv\Scripts\python.exe`.

After [configuring the environment](#configure-the-api-environment), run this from `sahaya-api` to start every service enabled in `.env`.

```powershell
python -m app
```

The launcher starts a separate process on each service's port. Press **Ctrl+C** in the launcher's terminal to stop the processes it started. For frontend development, run Vite separately using the [web setup guide](../sahaya-web/README.md#start-in-development).

### Start a service by itself

Run the command for the service you want. The API defaults to enabled. The other three services are opt-in.

| Service | Enable setting | Command | Health |
| --- | --- | --- | --- |
| Web API | `API_ENABLED=true` | `python -m uvicorn app.main:app --host 127.0.0.1 --port 7861` | [API health](http://127.0.0.1:7861/api/health) |
| Telegram | `TELEGRAM_ENABLED=true` | `python -m uvicorn app.entrypoints.telegram:app --host 127.0.0.1 --port 7862` | [Telegram health](http://127.0.0.1:7862/health) |
| WhatsApp | `WHATSAPP_ENABLED=true` | `python -m uvicorn app.entrypoints.whatsapp:app --host 127.0.0.1 --port 7863` | [WhatsApp health](http://127.0.0.1:7863/health) |
| Twilio | `TWILIO_ENABLED=true` | `python -m uvicorn app.entrypoints.twilio:app --host 127.0.0.1 --port 7864` | [Twilio health](http://127.0.0.1:7864/health) |

The health endpoints report whether each service is ready. Disabled or unconfigured services return HTTP 503. Telegram, WhatsApp, and Twilio can each run without starting the web API.

## Configure the API environment

Copy [`.env.example`](.env.example) to `.env` in `sahaya-api` if you do not already have one. The Python entry points load that file regardless of where you start them. Restart affected processes after changing settings.

| Settings group | What to configure |
| --- | --- |
| Google AI, shared | For Vertex AI, set `USE_VERTEX=true`, `GOOGLE_CLOUD_PROJECT`, and `GOOGLE_CLOUD_LOCATION`, then run `gcloud auth application-default login` with a Google account that has project access. For a Gemini API key, set `USE_VERTEX=false` and `GOOGLE_API_KEY`. |
| Services | Enable the processes you intend to run. Find the channel-specific settings below. |
| Models and data | The example lists optional overrides for chat, voice, document analysis, and the knowledge base. |
| Logging | Override the default `logs` directory with `SAHAYA_LOG_DIR`. |

Keep provider credentials in `.env` or your hosting provider's secret settings. The [web setup guide](../sahaya-web/README.md#configure-the-web-environment) covers the frontend settings.

## Use the web API

With the web API running, open the [interactive API documentation](http://127.0.0.1:7861/docs) or send a text question from PowerShell.

```powershell
$body = @{
    session_id = [guid]::NewGuid().ToString()
    message = "What should I bring to replace a lost NIC?"
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:7861/api/chat -ContentType 'application/json' -Body $body
```

Reuse the same `session_id` for follow-up messages. The [web README](../sahaya-web/README.md) covers chat, voice calls, and document uploads in the browser.

The reply includes `details` when Sahaya used a service record, an office, or asked which of two services applies. The web chat shows it in its checklist panel. The field is left out otherwise.

## Officer console

Officers review, edit, and approve the service records Sahaya answers from, at [`/officer`](http://127.0.0.1:7861/officer) on the web API.

1. Set `OFFICER_PASSWORD` in `.env` and restart the web API. Without it, the console and its API stay switched off. Share the password only with officers.
2. Optionally set `OFFICER_SECRET` to keep officers signed in across restarts. `OFFICER_SESSION_HOURS` defaults to 8. Five wrong passwords block sign-in for five minutes.

The console follows these rules:

- **Approval** — Editing an approved record sends it back to draft until an officer approves it again. Approval needs an official `source_url`. Citizens see only "Approved by Sahaya officer", never a name.
- **Checks** — Form links must be official `https://….gov.lk` addresses. Citizen-facing text cannot contain internal record IDs such as `nic_lost`; name the other service in words.
- **From a notice** — A photo or pasted text of an official notice becomes a draft record. Nothing is saved until the officer reviews it, adds the official source link, and presses Save.
- **Test search** — Ask a question the way a citizen would, to confirm it finds the record.
- **Audit** — Every save, approval, and unapproval is appended to `data/kb/audit.jsonl`, which is not committed.

## Use the messaging and phone services

### Telegram

Use a dedicated Telegram account. Set `TG_API_ID`, `TG_API_HASH`, and `TG_PHONE` for interactive sign-in, then run `python -m app.channels.telegram_login`.

The command saves `sahaya.session` by default and prints a `TG_SESSION_STRING=...` line. To host it, set `TG_SESSION_STRING` as a secret alongside `TG_API_ID`, `TG_API_HASH`, and `TELEGRAM_ENABLED=true`. The Telegram process prefers the string and otherwise loads the local session file. `TG_PHONE` is only needed for interactive sign-in.

Keep both forms of the session private. Stop the local Telegram process before starting a hosted copy with the same session, and run one worker per account. `TG_MAX_CALLS` defaults to three concurrent calls. To retain the update state used for the one-hour offline message catch-up across restarts, use a session file on persistent storage.

### WhatsApp

Set `WHATSAPP_ENABLED=true`, `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`, and `WHATSAPP_WEBHOOK_VERIFICATION_TOKEN`. Configure the Meta webhook with the WhatsApp process's public HTTPS URL ending in `/whatsapp`, enter the verification token, and subscribe to messages and calls. This process handles text, calls, photos with captions, and generated PDF replies.

### Twilio

Set `TWILIO_ENABLED=true`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_PUBLIC_BASE_URL`. Use the public HTTPS origin serving the Twilio process, such as `https://voice.example.com`. Configure your Twilio number's incoming Voice webhook to send a POST to `/twilio/voice` on that origin. The service returns TwiML connecting the call to `/twilio/media` over a secure WebSocket. The webhook and WebSocket validate Twilio signatures.

For an outbound test call, also set `TWILIO_NUMBER` and `TWILIO_TEST_TO_NUMBER`. With the Twilio service already reachable, run `python -m app.channels.twilio`. This command places a real call. The mocked suite makes no calls.

## Run tests

From `sahaya-api`, run `python -m unittest discover -s tests`. The provider tests use synthetic requests and mock outbound calls.

## Evaluation

The [evaluation set](eval/README.md) has 40 questions in English, Sinhala, Tamil, Singlish, and Tanglish. It checks search, reply language, fees, source and approval lines, and made-up sources. It also writes a ratings sheet for native-speaker reviewers.

```powershell
python -m eval.run_eval            # search and language detection only
python -m eval.run_eval --answers  # real chat answers; uses the Gemini API
```

Results go to `eval/results/`, which is not committed.

## Document tools

- **Web** — Open **Documents** in the assistant to explain a letter, check documents, or prepare a NIC PDF. Letter explanations use one photo. A readiness check accepts up to four JPEG, PNG, or WebP photos, with a 5 MB limit per file.
- **Telegram and WhatsApp** — Attach a photo with `/explain en` or `/check nic_lost en` as its caption. Use `si` for Sinhala, `ta` for Tamil, and `en` for English. Checks use one photo per message. Send `/vision` to see the approved service IDs and supported form fields.
- **Messaging PDF** — Send `/prefill nic_lost` followed by one `key=value` per line, such as `name_en_given=Sample`. Sahaya sends the result back as a PDF attachment.

For filled official PDFs, put the matching DRP Form B PDF at `data/vision/forms/drp-form-b.pdf` under `sahaya-api`. Service-specific templates can use `nic_first_time.pdf`, `nic_lost.pdf`, or `nic_damaged.pdf`. Add Noto Sinhala and Tamil `.ttf` fonts under `data/vision/fonts` for those scripts. `SAHAYA_VISION_DATA_DIR` can point at an alternate asset directory. When a template is unavailable, Sahaya returns a labelled review sheet. See the [vision asset layout](data/vision/README.md).

Uploads are processed in memory. Gemini receives the normalized image for analysis, and results mask full NIC numbers. Run local checks with synthetic photos. `VISION_MODEL` and `VISION_LOCATION` override the model and region for document analysis.

## Logs

Each process creates a rotating UTF-8 log in `sahaya-api/logs`. Override the directory with `SAHAYA_LOG_DIR`. Files rotate at 5 MB with a 14-day archive retention policy.

| File | Contents |
| --- | --- |
| `api.log` | Web API process, including browser chat, calls, and documents |
| `web.log`, `voice.log`, `vision.log` | Component logs from the web API process |
| `telegram.log` | Telegram connection, messaging, and call events |
| `whatsapp.log` | Meta webhook, messaging, and call events |
| `twilio.log` | Twilio webhook and call events |
