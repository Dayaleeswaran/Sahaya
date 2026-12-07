import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from telethon.crypto import AuthKey
from telethon.sessions import StringSession

from app.channels import telegram_login
from app.channels.telegram import Telegram
from app.settings import TelegramSessionError, telegram_session


def make_session():
    session = StringSession()
    session.set_dc(2, "192.0.2.10", 443)
    session.auth_key = AuthKey(bytes(range(256)))
    return session


class TelegramSessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.api_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("app.settings.API_DIR", self.api_dir))
        self.enterContext(patch.dict(os.environ, {
            "TG_API_ID": "123",
            "TG_API_HASH": "test-api-hash",
            "TG_PHONE": "+10000000000",
            "TG_SESSION_STRING": "",
        }))

    def test_bot_loads_hosted_session_without_local_file(self):
        os.environ["TG_SESSION_STRING"] = make_session().save()
        with patch("app.channels.telegram.TelegramClient") as client, patch("app.channels.telegram.PyTgCalls"):
            Telegram()

        session, api_id, api_hash = client.call_args.args
        self.assertIsInstance(session, StringSession)
        self.assertEqual(session.save(), os.environ["TG_SESSION_STRING"])
        self.assertEqual((api_id, api_hash), (123, "test-api-hash"))
        self.assertFalse((self.api_dir / "sahaya.session").exists())

    def test_runtime_uses_existing_file_without_env_session(self):
        file = self.api_dir / "sahaya.session"
        with self.assertRaises(TelegramSessionError):
            telegram_session()
        file.touch()
        self.assertEqual(telegram_session(), str(file))

    def test_malformed_env_session_is_rejected_without_exposing_it(self):
        os.environ["TG_SESSION_STRING"] = "1malformed"
        with self.assertRaises(TelegramSessionError) as error:
            telegram_session()
        self.assertNotIn(os.environ["TG_SESSION_STRING"], str(error.exception))

    async def test_login_prints_export_and_disconnects(self):
        client = SimpleNamespace(start=AsyncMock(), disconnect=AsyncMock(), session=make_session())
        output = io.StringIO()
        with patch.object(telegram_login, "TelegramClient", return_value=client) as create_client:
            with redirect_stdout(output):
                await telegram_login.main()

        self.assertEqual(create_client.call_args.args[0], str(self.api_dir / "sahaya.session"))
        client.start.assert_awaited_once()
        client.disconnect.assert_awaited_once()
        self.assertIn(f"TG_SESSION_STRING={client.session.save()}", output.getvalue().splitlines())
