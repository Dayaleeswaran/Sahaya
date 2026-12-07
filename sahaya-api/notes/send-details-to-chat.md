# Improvement: "Send the details to my chat" during a voice call

**Status:** Proposed. Not built yet.
**Area:** Voice + WhatsApp (Daya)
**Effort:** About half a day, including tests

## Problem

On a call, Sahaya reads out the office address, phone number, opening hours and the list of documents. Callers,
especially elderly ones, forget these details by the time they reach the office, and they may not be able to write
them down while on the phone.

## What the caller experiences

1. On a call, the caller asks, for example: "I lost my NIC. Which office do I go to? I live in Kandy."
2. Sahaya answers by voice.
3. The caller says **"Send the details to my chat"**, "WhatsApp it to me" or "Text me that", in Sinhala, Tamil or English.
4. Sahaya replies: "I've sent the details to your chat."
5. A message arrives in the caller's WhatsApp chat with Sahaya:

```
📋 Details from your call with Sahaya

*Replace a lost National Identity Card (NIC)*
1. Report the lost card at your local police station and keep the police report.
2. Get the application form and have it certified by your Grama Niladhari.
3. Hand in the application at your Divisional Secretariat with the documents below.
• Police report about the lost NIC
• Birth certificate (original or certified copy)
• Recent photographs as stated on the application form
• Grama Niladhari certification on the form

*Kandy Four Gravets and Gangawata Korale Divisional Secretariat*
📍 <address from the Google Maps listing>
📞 <phone from the Google Maps listing>
🕘 Mon-Fri 8:30 AM-4:15 PM; Sat-Sun closed
🗺️ <Google Maps link>
Source: Google Maps listing and the official government website (ds.gov.lk)

Please call the office to confirm before you travel.
```

Sinhala and Tamil callers get the message in their own language. Office names, phone numbers and links stay unchanged.

## Where it works

| Channel | Who gets the message |
|---|---|
| Real WhatsApp call | The caller's own WhatsApp chat. The caller's number is in the call event (`WhatsAppConnectCall.from_`). |
| WhatsApp simulator (`/simulator`) | The same simulator chat window, during or right after the call. |
| Website web call (port 7860) | Nobody: no chat is linked. Sahaya says it can only send details during a WhatsApp call. |

## Rules (responsible behaviour)

- **Only real results are sent.** The message is built from what Sahaya actually found during the call: the service
  record from `search_gov_kb` and the office result from `find_office`. The AI does not write or invent any facts.
- **Nothing found yet → nothing sent.** Sahaya says it hasn't found any details to send yet.
- **No personal data.** The message contains only service and office information, never NIC numbers or anything else
  the caller said.
- **Sources stay visible.** Every office card keeps its source line and "please call to confirm".
- **Quiet mode still applies.** If the caller has made Sahaya quiet, nothing is said until they say "Sahaya".

## How it works

1. **Per-call memory (`bot.py`):** each call gets a small `CallContext` with:
   - `chat_to`: who to send to. Real call: the caller's WhatsApp number. Simulator: `sim-<session>`. Web call: none.
   - `facts`: the service records and office results found in this call, without duplicates.
2. **Per-call tools (`tools.py`):** `make_tools(ctx)` replaces the global `TOOLS`. The existing `search_gov_kb` and
   `find_office` handlers also save their results into `ctx.facts`.
3. **New voice tool `send_to_chat(lang)`:**
   - no chat linked → `{sent: false, reason: "not linked to a chat"}`
   - no facts yet → `{sent: false, reason: "nothing to send yet"}`
   - otherwise it formats the message from `ctx.facts`, translates it for Sinhala or Tamil (keeping names, numbers and
     links), sends it, and returns `{sent: true}`.
4. **Sending:** `whatsapp_server.py` registers its existing `_send()` with the bot through
   `bot.set_chat_sender(...)`, which avoids a circular import. Real users get it through the WhatsApp Cloud API;
   simulator users get it in their outbox.
5. **Simulator:** the call request includes the page's `session`. A new endpoint, `GET /simulator/inbox?session=…`,
   returns waiting messages, and the page checks it every 2 seconds so the message appears in the chat.
6. **Voice prompt:** when asked to send, text or WhatsApp the details, call `send_to_chat`, then say one short sentence
   that it's sent. Don't read the whole message out again unless asked.

## Files to change

| File | Change |
|---|---|
| `bot.py` | `CallContext`, `chat_to` from the call info, `set_chat_sender()`, per-call tools |
| `tools.py` | `make_tools(ctx)`, saving facts, `send_to_chat` and the message formatter |
| `chat.py` | `translate(text, lang)` for Sinhala and Tamil messages |
| `prompt.py` | Voice rule for "send the details to my chat" |
| `whatsapp_server.py` | Register the sender, pass the session with simulator calls, `/simulator/inbox` |
| `static/simulator.html` | Send the session with the call, check the inbox and show new messages |

## How to test

1. **Formatter:** one service result plus one office result produce the message above (English). The Tamil version
   keeps the phone number and link unchanged.
2. **Simulator voice call** (spoken test caller): "I lost my NIC" → "Which office? I live in Kandy" → "Send the details
   to my chat". Check that the log shows `send_to_chat` and the message appears in the simulator chat.
3. **Web call (port 7860):** asking to send gets a polite "can't send here", with no errors.
4. **Nothing found yet:** asking to send at the start of a call gets "I haven't found any details to send yet".
5. **Regression:** quiet mode, office lookup and the WhatsApp webhook tests still pass.

## Limits

- **Real WhatsApp needs Meta business verification.** Until then, it only works in the simulator.
- WhatsApp allows a free-form business message within 24 hours of the user contacting the business. A user's call
  opens that window, so sending during or right after the call is allowed.
- The message is only as good as the results found in the call. Office details come from a web/Maps search, which is
  why the message keeps the source and "please call to confirm".
