"""Ask Twilio to ring MY_PHONE and connect the call to the Sahaya bot.

Needs the optional Pipecat Twilio runner:  python -m app.services.voice -t twilio -x <NGROK_HOST>
Run:                        python -m app.channels.twilio
"""

import os
import sys
from xml.sax.saxutils import quoteattr

import requests

import app.settings  # Load the shared environment for this standalone utility.

REQUIRED = ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_NUMBER", "MY_PHONE", "NGROK_HOST"]


def main():
    missing = [name for name in REQUIRED if not os.getenv(name)]
    if missing:
        sys.exit(f"Fill these in sahaya-api/.env first: {', '.join(missing)}")

    sid = os.environ["TWILIO_ACCOUNT_SID"]
    token = os.environ["TWILIO_AUTH_TOKEN"]
    host = os.environ["NGROK_HOST"].removeprefix("https://").removeprefix("http://").rstrip("/")

    twiml = (
        "<Response><Connect>"
        f"<Stream url={quoteattr(f'wss://{host}/ws')} />"
        "</Connect></Response>"
    )

    resp = requests.post(
        f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
        auth=(sid, token),
        data={"To": os.environ["MY_PHONE"], "From": os.environ["TWILIO_NUMBER"], "Twiml": twiml},
        timeout=30,
    )

    if resp.ok:
        print(f"Calling {os.environ['MY_PHONE']} ... (call id {resp.json()['sid']})")
        print("Answer the phone. On a trial account, press any key after the trial message.")
    else:
        detail = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
        sys.exit(f"Twilio refused the call ({resp.status_code}): {detail}")


if __name__ == "__main__":
    main()
