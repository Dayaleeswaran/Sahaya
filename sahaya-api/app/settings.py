from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from struct import error as StructError
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from dotenv import load_dotenv

if TYPE_CHECKING:
    from telethon.sessions import StringSession

API_DIR = Path(__file__).resolve().parents[1]
WORKSPACE = API_DIR.parent

load_dotenv(API_DIR / ".env")


def log_directory() -> Path:
    return API_DIR / os.getenv("SAHAYA_LOG_DIR", "logs")


def service_enabled(name: str, *, default: bool = False) -> bool:
    return os.getenv(f"{name}_ENABLED", str(default)).strip().lower() == "true"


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

    @classmethod
    def from_env(cls) -> WhatsAppSettings:
        return cls(
            token=os.getenv("WHATSAPP_TOKEN", ""),
            phone_number_id=os.getenv("WHATSAPP_PHONE_NUMBER_ID", ""),
            app_secret=os.getenv("WHATSAPP_APP_SECRET", ""),
            verify_token=os.getenv("WHATSAPP_WEBHOOK_VERIFICATION_TOKEN", ""),
            api_version=os.getenv("WHATSAPP_API_VERSION", "v25.0"),
        )


@dataclass(frozen=True)
class WebSettings:
    log_dir: Path
    web_dist: Path
    enabled: bool = True

    @classmethod
    def from_env(cls) -> WebSettings:
        return cls(
            log_dir=log_directory(),
            web_dist=WORKSPACE / "sahaya-web" / "dist",
            enabled=service_enabled("API", default=True),
        )


@dataclass(frozen=True)
class TwilioSettings:
    account_sid: str
    auth_token: str
    public_base_url: str

    @property
    def configured(self) -> bool:
        try:
            url = urlsplit(self.public_base_url)
            if url.port == 0:
                return False
        except ValueError:
            return False
        return bool(
            self.account_sid and self.auth_token and url.scheme == "https" and url.hostname
            and url.username is None and not (url.path or url.query or url.fragment)
        )

    @classmethod
    def from_env(cls) -> TwilioSettings:
        base_url = os.getenv("TWILIO_PUBLIC_BASE_URL", "").strip()
        if not base_url and (legacy_host := os.getenv("NGROK_HOST", "").strip()):
            base_url = legacy_host if "://" in legacy_host else f"https://{legacy_host}"
        return cls(
            account_sid=os.getenv("TWILIO_ACCOUNT_SID", "").strip(),
            auth_token=os.getenv("TWILIO_AUTH_TOKEN", "").strip(),
            public_base_url=base_url.rstrip("/"),
        )
