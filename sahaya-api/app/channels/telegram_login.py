"""One-time login for the Sahaya Telegram account.

Run it YOURSELF in a terminal (it asks for the code Telegram sends you):
    .venv\\Scripts\\python -m app.channels.telegram_login

It creates `sahaya.session`, which keeps Sahaya logged in. That file is a secret (like a password):
never share it and never commit it (it is in .gitignore).
"""

import asyncio
import os
import sys

from app.settings import telegram_session_path
from telethon import TelegramClient

async def main():
    client = TelegramClient(str(telegram_session_path()), int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    # Telethon asks for the login code (and your 2-step password, if set) in this terminal.
    await client.start(phone=os.environ["TG_PHONE"])
    me = await client.get_me()
    print(f"\nLogged in as {me.first_name} (@{me.username or 'no username'}). sahaya.session is saved.")
    print("Set TELEGRAM_ENABLED=true and start the FastAPI service.")
    await client.disconnect()


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(main())
