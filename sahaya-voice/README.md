# Sahaya voice (Daya)

Voice assistant prototype: **Pipecat 1.17 + Gemini Live (`gemini-3.8-live`)**, talking Sinhala, Tamil and English
through a browser call page. Answers come from the `search_gov_kb` tool (sample data for now).

| File | What it does |
|---|---|
| `bot.py` | Pipeline (mic → Gemini Live → speaker) and the dev server at http://localhost:7860 |
| `prompt.py` | Sahaya system instruction + greeting |
| `tools.py` | Shared tool contract. `search_gov_kb()` uses **SAMPLE records** — replace with Sasi's approved KB |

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
- Swap the stub data in `tools.py` for the real knowledge base.
