# Sahaya API

One FastAPI process handles website chat and calls, the WhatsApp webhook, and the optional Telegram connection. Each channel uses the same chat, voice, knowledge-base, and form services.

## Run locally

From this directory in PowerShell, set up the Python environment once.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Copy the example only when you need a new configuration. The API also looks for an existing `../sahaya-voice/.env` when there is no `.env` here.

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

Set `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`, and `WHATSAPP_WEBHOOK_VERIFICATION_TOKEN`. In Meta, set your public HTTPS callback to `/whatsapp`, enter the verification token, and subscribe to messages and calls. The same FastAPI process handles both. Photos and voice notes receive a prompt to send text or place a call.

### Telegram

Use a dedicated Telegram account and set `TG_API_ID`, `TG_API_HASH`, and `TG_PHONE`. Create the local login session once, then set `TELEGRAM_ENABLED=true` and start FastAPI.

```powershell
.\.venv\Scripts\python.exe -m app.channels.telegram_login
```

Telegram handles text, voice notes, locations, calls, and callbacks in the API process. Run one API worker per Telegram account. Keep the Telegram session files private and restart FastAPI after changing channel configuration.

`TG_MAX_CALLS` sets the simultaneous call limit, with three lines by default. Each call has its own Gemini Live session. Telegram also answers messages received while offline if they are less than one hour old.

## Logs

The app creates rotating UTF-8 logs in `sahaya-api/logs`. Override the directory with `SAHAYA_LOG_DIR`. Files rotate at 5 MB with a 14-day archive retention policy.

| File | Contents |
| --- | --- |
| `api.log` | Combined application messages and server warnings and errors |
| `web.log` | Website chat requests and call signaling |
| `voice.log` | Shared call pipeline and Pipecat lifecycle |
| `whatsapp.log` | Webhook, delivery, and call events |
| `telegram.log` | Connection, messaging, and call events |

Use `api.log` when following a request across a channel and a shared service.
