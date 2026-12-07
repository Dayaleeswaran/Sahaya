from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from struct import error as StructError
from typing import TYPE_CHECKING

from dotenv import load_dotenv

if TYPE_CHECKING:
    from telethon.sessions import StringSession

API_DIR = Path(__file__).resolve().parents[1]
WORKSPACE = API_DIR.parent

load_dotenv(API_DIR / ".env")


class TelegramSessionError(RuntimeError):
    """A Telegram session configuration error with a message safe to log."""


def telegram_session(*, allow_new: bool = False) -> str | StringSession:
    encoded = os.getenv("TG_SESSION_STRING", "").strip()
    if encoded:
        from telethon.sessions import StringSession

        try:
            session = StringSession(encoded)
            if session.auth_key is None:
                raise ValueError("Missing authorization key")
        except (ValueError, StructError):
            raise TelegramSessionError("TG_SESSION_STRING is invalid. Export a new session with telegram_login.") from None
        return session

    path = API_DIR / "sahaya.session"
    if not allow_new and not path.is_file():
        raise TelegramSessionError("Set TG_SESSION_STRING or run the one-time Telegram login.")
    return str(path)


@dataclass(frozen=True)
class WhatsAppSettings:
    token: str
    phone_number_id: str
    app_secret: str
    verify_token: str
    api_version: str

    @property
    def configured(self) -> bool:
        return all((self.token, self.phone_number_id, self.app_secret, self.verify_token))


@dataclass(frozen=True)
class Settings:
    log_dir: Path
    web_dist: Path
    telegram_enabled: bool
    whatsapp: WhatsAppSettings

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            log_dir=API_DIR / os.getenv("SAHAYA_LOG_DIR", "logs"),
            web_dist=WORKSPACE / "sahaya-web" / "dist",
            telegram_enabled=os.getenv("TELEGRAM_ENABLED", "false").lower() == "true",
            whatsapp=WhatsAppSettings(
                token=os.getenv("WHATSAPP_TOKEN", ""),
                phone_number_id=os.getenv("WHATSAPP_PHONE_NUMBER_ID", ""),
                app_secret=os.getenv("WHATSAPP_APP_SECRET", ""),
                verify_token=os.getenv("WHATSAPP_WEBHOOK_VERIFICATION_TOKEN", ""),
                api_version=os.getenv("WHATSAPP_API_VERSION", "v25.0"),
            ),
        )
