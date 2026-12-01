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

## Next
- Phone calls through Twilio (`python bot.py -t twilio`).
- Swap the stub data in `tools.py` for the real knowledge base.
