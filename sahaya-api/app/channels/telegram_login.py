"""Sign in to Telegram and export a private session string for hosting."""

import asyncio
import os
import sys

from app.settings import telegram_session
from telethon import TelegramClient
from telethon.sessions import StringSession


async def main():
    session = telegram_session(allow_new=True)
    client = TelegramClient(session, int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    try:
        # Telethon asks for the phone's code and any two-step password only when signing in.
        await client.start(phone=lambda: os.environ["TG_PHONE"])
        encoded = StringSession.save(client.session)
        if not encoded:
            raise RuntimeError("Telegram signed in without an exportable session.")
        if isinstance(session, str):
            print("Local Telegram session saved to sahaya.session.")
        print("Keep the following line private and copy it into your hosting environment:")
        print(f"TG_SESSION_STRING={encoded}")
        print("Set TELEGRAM_ENABLED=true and run uvicorn app.entrypoints.telegram:app --port 7862.")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(main())
