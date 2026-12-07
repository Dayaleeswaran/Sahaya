# Sahaya API and channels

The web API, Telegram, WhatsApp, and Twilio are independent FastAPI processes. They use the same Python chat, voice, knowledge base, and document code.

## Run locally

From `sahaya-api` in PowerShell, set up the environment once. Copy the example only if you need to create a new `.env`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

For Vertex AI, set `USE_VERTEX=true`, `GOOGLE_CLOUD_PROJECT`, and `GOOGLE_CLOUD_LOCATION`. Run `gcloud auth application-default login` with access to the Google Cloud project. For Gemini API-key authentication, set `USE_VERTEX=false` and `GOOGLE_API_KEY`.

Start only the services you want, each in its own terminal or hosting process. A disabled service returns HTTP 503 from its health endpoint. The API defaults to enabled. Channels default to disabled and only check their own configuration.

| Service | Enable setting | Command | Health |
| --- | --- | --- | --- |
| Web API | `API_ENABLED=true` | `python -m uvicorn app.main:app --host 127.0.0.1 --port 7861` | [API health](http://127.0.0.1:7861/api/health) |
| Telegram | `TELEGRAM_ENABLED=true` | `python -m uvicorn app.entrypoints.telegram:app --host 127.0.0.1 --port 7862` | [Telegram health](http://127.0.0.1:7862/health) |
| WhatsApp | `WHATSAPP_ENABLED=true` | `python -m uvicorn app.entrypoints.whatsapp:app --host 127.0.0.1 --port 7863` | [WhatsApp health](http://127.0.0.1:7863/health) |
| Twilio | `TWILIO_ENABLED=true` | `python -m uvicorn app.entrypoints.twilio:app --host 127.0.0.1 --port 7864` | [Twilio health](http://127.0.0.1:7864/health) |

For example, set `TELEGRAM_ENABLED=true` and run just the Telegram command to run the bot on its own. Add any other channel by starting its command separately. To migrate an existing deployment, move its channel processes to the new commands. Existing environment credentials can stay in `sahaya-api/.env`. Set the new WhatsApp or Twilio flag before starting that channel.

### Website

Run `pnpm.cmd dev` in `sahaya-web` for development and open [Sahaya Assistant](http://localhost:5173/assistant). Vite forwards `/api` to the web API on port 7861. For a single website process, build the frontend with `pnpm.cmd build`, start the web API, and open [Sahaya Assistant](http://localhost:7861/assistant). Existing `/simulator` links continue to work.

Set `SAHAYA_API_URL` in the web app's Vite environment if you change the local API address. Use `VITE_WHATSAPP_URL` to point the website's WhatsApp button at your WhatsApp account.

### Telegram

Use a dedicated Telegram account. Set `TG_API_ID`, `TG_API_HASH`, and `TG_PHONE` for interactive sign-in, then run `python -m app.channels.telegram_login`.

The command saves `sahaya.session` by default and prints a `TG_SESSION_STRING=...` line. To host it, set `TG_SESSION_STRING` as a secret alongside `TG_API_ID`, `TG_API_HASH`, and `TELEGRAM_ENABLED=true`. The Telegram process prefers the string and otherwise loads the local session file. `TG_PHONE` is only needed for interactive sign-in.

Keep both forms of the session private. Stop the local Telegram process before starting a hosted copy with the same session, and run one worker per account. `TG_MAX_CALLS` defaults to three concurrent calls. To retain the update state used for the one-hour offline message catch-up across restarts, use a session file on persistent storage.

### WhatsApp

Set `WHATSAPP_ENABLED=true`, `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`, and `WHATSAPP_WEBHOOK_VERIFICATION_TOKEN`. Configure the Meta webhook with the WhatsApp process's public HTTPS URL ending in `/whatsapp`, enter the verification token, and subscribe to messages and calls. This process handles text, calls, photos with captions, and generated PDF replies.

### Twilio

Set `TWILIO_ENABLED=true`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_PUBLIC_BASE_URL`. Use the public HTTPS origin serving the Twilio process, such as `https://voice.example.com`. Configure your Twilio number's incoming Voice webhook to send a POST to `/twilio/voice` on that origin. The service returns TwiML connecting the call to `/twilio/media` over a secure WebSocket. The webhook and WebSocket validate Twilio signatures.

For an outbound test call, also set `TWILIO_NUMBER` and `TWILIO_TEST_TO_NUMBER`. With the Twilio service already reachable, run `python -m app.channels.twilio`. This command places a real call. The mocked suite makes no calls.

Run the offline tests from `sahaya-api` with `python -m unittest discover -s tests`. The provider tests use synthetic requests and mock outbound calls.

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
