# Improvement: Sahaya on Telegram (chat, voice and "send to my chat")

**Status:** Proposed. Not built yet.
**Area:** Channels (Daya)
**Effort:** Chat and voice notes about 1 day; voice call Mini App about 1 more day

## Why

- WhatsApp is blocked until Meta verifies the business (Bozon). **Telegram needs no business verification**: a bot is
  created in minutes with @BotFather, for free.
- It gives the team a **real messaging channel for the demo now**, using the same brain as WhatsApp: `chat.py`,
  `search_gov_kb`, `find_office`, the language-style fix and the voice bot.
- WhatsApp stays the main channel for Sri Lanka, since far more people use it, especially elderly and rural users.
  Telegram is an extra channel, not a replacement.

## What users get

| Feature | How it works on Telegram |
|---|---|
| 💬 Chat in Sinhala, Tamil, English, Singlish, Tanglish | Same as WhatsApp: messages go to `chat.reply()`. Answers come from `search_gov_kb`, office details from `find_office`. |
| 🏢 "Which office do I go to?" | Same office card: address, phone, hours, map link, source and "please call to confirm". |
| 📞 Live voice call | **Telegram bots cannot receive phone calls.** Instead, the bot shows a **"📞 Call Sahaya"** button that opens a **Telegram Mini App** (a web page inside Telegram) running our browser call (`/simulator/call` WebRTC path) with the same voice bot, quiet mode and office lookup. |
| 🎤 Voice notes | User sends a voice note. Gemini understands the audio, the reply is written as text and can also be sent back as a voice note (Gemini/Cloud text-to-speech). |
| 📋 "Send the details to my chat" | During the Mini App call, the caller says it and the bot sends the card to the same Telegram chat. There's no 24-hour limit once the user has started the bot. See `send-details-to-chat.md`. |
| 📷 Photos | Same as WhatsApp for now ("please type or call"). Later goes to the document check (vision/forms). |

## How it works

```
Telegram user ──> Telegram Bot API ──> webhook https://<ngrok-host>/telegram ──> telegram_server (same app as WhatsApp)
                                                                   ├── text   → chat.reply(user, text) → sendMessage
                                                                   ├── voice  → Gemini (audio) → reply text (+ voice note)
                                                                   └── /start → welcome + "📞 Call Sahaya" Mini App button
Mini App (web page inside Telegram) ── WebRTC ──> /simulator/call-style endpoint ──> bot.bot() voice pipeline
```

1. **Create the bot:** @BotFather → `/newbot` → token in `.env` as `TELEGRAM_BOT_TOKEN`. Set the bot name, photo
   (Sahaya logo) and description.
2. **Webhook:** add `POST /telegram` to `whatsapp_server.py`, checked with Telegram's secret-token header
   (`X-Telegram-Bot-Api-Secret-Token`). Register it with `setWebhook` on the same ngrok domain
   (`lethargy-naming-pamphlet.ngrok-free.dev`). For local testing without ngrok, long polling (`getUpdates`) also works.
3. **Messages:** reuse `_handle_message` logic with a Telegram sender: `chat_id` → `sendMessage`, using
   `parse_mode=MarkdownV2` or plain text. Telegram's bold is `*bold*` like WhatsApp, but special characters must be escaped.
4. **Voice notes:** download the `.ogg` with `getFile`, send the audio to Gemini, answer as usual, optionally reply
   with `sendVoice`.
5. **Mini App call:** the Mini App page is a copy of the simulator's call screen. Telegram Mini Apps run over HTTPS
   (ngrok) and can use the microphone. It connects with WebRTC exactly like the simulator call, and passes the
   Telegram user id so "send to my chat" knows the chat. Verify the Mini App `initData` signature with the bot token
   before trusting the user id.
6. **Privacy:** store only the Telegram `chat_id` needed to reply, during the session. No phone numbers, no message
   logs with personal details.

## Files to change / add

| File | Change |
|---|---|
| `whatsapp_server.py` (or new `telegram_bot.py`) | `/telegram` webhook, secret check, routes text, voice and /start |
| `chat.py` | Reused as is; small helper to escape Telegram MarkdownV2 |
| `static/telegram-call.html` | Mini App call screen (from `simulator.html`), validates `initData` |
| `bot.py` / `tools.py` | Reuse the per-call `chat_to` from the "send to my chat" improvement, with a Telegram sender |
| `.env.example` | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET` |

## How to test

1. Chat: send messages in all five language styles → same answers as the WhatsApp simulator.
2. Office: "I live in Thonikkal, which office?" → the Vavuniya DS card.
3. Voice note in Tamil → correct reply.
4. Mini App: tap "📞 Call Sahaya" in Telegram on a phone → talk, try quiet mode, ask for the office, then
   "send the details to my chat" → the card appears in the Telegram chat.
5. Security: a webhook call without the secret header is rejected; a Mini App call with a forged `initData` is rejected.

## Limits

- **No real phone-style incoming calls to bots.** The Mini App call is a web call inside Telegram. Workarounds using
  a personal Telegram account to answer calls ("userbots") break Telegram's rules and are not recommended.
- Fewer Sri Lankans use Telegram than WhatsApp, especially among the people Sahaya is meant for.
- Like WhatsApp, the server must be running and reachable (ngrok or cloud hosting) for the bot to answer.
