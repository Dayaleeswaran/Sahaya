# Sahaya API

One FastAPI process handles website chat and calls, the WhatsApp webhook, and the optional Telegram connection. Each channel uses the same chat, voice, knowledge-base, and form services.

## Run locally

From this directory in PowerShell, set up the Python environment once.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Copy the example only when you need a new configuration. The API loads `sahaya-api/.env`.

For Vertex AI, set `USE_VERTEX=true`, `GOOGLE_CLOUD_PROJECT`, and `GOOGLE_CLOUD_LOCATION`. Run `gcloud auth application-default login` with a Google account that can invoke models in that project. For Gemini API-key authentication, set `USE_VERTEX=false` and `GOOGLE_API_KEY`.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 7861
```

For frontend development, run `pnpm.cmd dev` in `../sahaya-web`; Vite forwards `/api` requests to FastAPI on port 7861. For a single-process run, execute `pnpm.cmd build` there before starting FastAPI, then open [the assistant](http://localhost:7861/simulator).

Set `SAHAYA_API_URL` in the web app's Vite environment to use a different local API address. Use `VITE_WHATSAPP_URL` to point the website's WhatsApp button at your real WhatsApp account.

The website uses `POST /api/chat`, `POST /api/calls/offer`, and `DELETE /api/calls/{pc_id}`. Check liveness at `GET /api/health`.

Run the offline route and lifecycle tests from this directory with `python -m unittest discover -s tests`.

## Enable real channels

### WhatsApp

Set `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`, and `WHATSAPP_WEBHOOK_VERIFICATION_TOKEN`. In Meta, set your public HTTPS callback to `/whatsapp`, enter the verification token, and subscribe to messages and calls. The same FastAPI process handles both. Captioned images use the shared document tools.

### Telegram

Use a dedicated Telegram account and set `TG_API_ID`, `TG_API_HASH`, and `TG_PHONE` locally. Run the login command from this directory and follow the Telegram prompts.

```powershell
.\.venv\Scripts\python.exe -m app.channels.telegram_login
```

The login saves `sahaya.session` by default and prints a `TG_SESSION_STRING=...` line. To host the service, set `TG_SESSION_STRING` as a secret alongside `TG_API_ID`, `TG_API_HASH`, and `TELEGRAM_ENABLED=true`. FastAPI uses the session string when configured and otherwise loads the local session file. `TG_PHONE` is only needed for interactive sign-in.

Keep both forms of the session private. Stop the local service before starting a hosted copy with the same session. Run one API worker per Telegram account and restart FastAPI after changing channel configuration. Telegram handles text, voice notes, locations, calls, and callbacks in the API process.

`TG_MAX_CALLS` sets the simultaneous call limit, with three lines by default. Each call has its own Gemini Live session. Telegram can answer offline messages less than one hour old when it has saved update state. Use a session file on persistent storage to retain that state across restarts.

## Document tools

- **Web** — Open **Documents** in the assistant to explain a letter, check documents, or prepare a NIC PDF. Letter explanations use one photo. A readiness check accepts up to four JPEG, PNG, or WebP photos, with a 5 MB limit per file.
- **Telegram and WhatsApp** — Attach a photo with `/explain en` or `/check nic_lost en` as its caption. Use `si` for Sinhala, `ta` for Tamil, and `en` for English. Checks use one photo per message. Send `/vision` to see the approved service IDs and supported form fields.
- **Messaging PDF** — Send `/prefill nic_lost` followed by one `key=value` per line, such as `name_en_given=Sample`. Sahaya sends the result back as a PDF attachment.

For filled official PDFs, put the matching DRP Form B PDF at `data/vision/forms/drp-form-b.pdf` under `sahaya-api`. Service-specific templates can use `nic_first_time.pdf`, `nic_lost.pdf`, or `nic_damaged.pdf`. Add Noto Sinhala and Tamil `.ttf` fonts under `data/vision/fonts` for those scripts. `SAHAYA_VISION_DATA_DIR` can point at an alternate asset directory. When a template is unavailable, Sahaya returns a labelled review sheet. See the [vision asset layout](data/vision/README.md).

Uploads are processed in memory. Gemini receives the normalized image for analysis, and results mask full NIC numbers. Run local checks with synthetic photos. `VISION_MODEL` and `VISION_LOCATION` override the model and region for document analysis.

## Logs

The app creates rotating UTF-8 logs in `sahaya-api/logs`. Override the directory with `SAHAYA_LOG_DIR`. Files rotate at 5 MB with a 14-day archive retention policy.

| File | Contents |
| --- | --- |
| `api.log` | Combined application messages and server warnings and errors |
| `web.log` | Website chat requests and call signaling |
| `voice.log` | Shared call pipeline and Pipecat lifecycle |
| `vision.log` | Document analysis and PDF generation events |
| `whatsapp.log` | Webhook, delivery, and call events |
| `telegram.log` | Connection, messaging, and call events |

Use `api.log` when following a request across a channel and a shared service.
