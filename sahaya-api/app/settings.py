import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

API_DIR = Path(__file__).resolve().parents[1]
WORKSPACE = API_DIR.parent
LEGACY_DIR = WORKSPACE / "sahaya-voice"

env_path = API_DIR / ".env"
load_dotenv(env_path if env_path.is_file() else LEGACY_DIR / ".env")


def telegram_session_path() -> Path:
    session = API_DIR / "sahaya.session"
    legacy = LEGACY_DIR / session.name
    return legacy if not session.exists() and legacy.is_file() else session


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
