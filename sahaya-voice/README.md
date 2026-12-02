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

## WhatsApp chat + call (Meta Cloud API + ngrok)

One WhatsApp number, one webhook (`whatsapp_server.py`, port 7861):
- **Text message** → `chat.py` (Gemini Flash + the same `search_gov_kb`) → reply in the user's language/style
  (Sinhala, Tamil, English, Singlish, Tanglish).
- **Call** → the same voice pipeline as the web call (`bot.py`). Calls the citizen makes are free.
- Photo / voice note → short "please type or call" reply (documents are handled by the vision/forms work).

| File | What it does |
|---|---|
| `whatsapp_server.py` | Meta webhook: verifies signatures, routes messages → chat, calls → voice bot |
| `chat.py` | WhatsApp text agent; test locally with `python chat.py "mage NIC eka nathi una"` |

### Channel preview (simulator) — before Meta verification
```powershell
.venv\Scripts\python whatsapp_server.py          # then open http://localhost:7861/simulator
```
A phone-style chat page that runs the **same** message handling (`_handle_message` → `chat.reply` → `search_gov_kb`)
and the **same** voice pipeline (`bot.bot`) as real WhatsApp. Type or tap a sample chip to chat, 📷 to send a "photo",
📞 to talk. It is labelled as a simulator and is not connected to WhatsApp.

One-time setup (developers.facebook.com):
1. Create an app (use case: WhatsApp / "Connect with customers through WhatsApp"); WhatsApp → API Setup gives a
   **test number**, **Phone number ID** and a **temporary access token** (expires in 24 h). Add your own WhatsApp number as a recipient.
2. Fill `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET` (App settings → Basic) in `.env`.
   `WHATSAPP_WEBHOOK_VERIFICATION_TOKEN` is already generated.
3. Turn **calling on** for the number (phone number → Call settings), if Meta shows it for test numbers.

Each time:
```powershell
.venv\Scripts\python whatsapp_server.py          # WhatsApp chat + calls on port 7861
ngrok http 7861                                   # copy the https host
.venv\Scripts\python bot.py                       # optional: web call on port 7860
```
In Meta: WhatsApp → Configuration → Webhook: Callback URL `https://<ngrok-host>/whatsapp`, Verify token = the value in `.env`,
then subscribe to the **messages** and **calls** fields. On your phone: message the test number (chat), or tap 📞 (call).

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
