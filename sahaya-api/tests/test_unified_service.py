import hashlib
import hmac
import json
import sys
import tempfile
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.channels.whatsapp import WhatsApp
from app.main import create_app
from app.services import chat
from app.settings import Settings, WhatsAppSettings


class UnifiedServiceTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("app.main.voice.keep_warm", new_callable=AsyncMock))
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        self.dist = self.root / "dist"
        self.dist.mkdir()
        (self.dist / "index.html").write_text("<title>Sahaya</title>", encoding="utf-8")
        self.logs = self.root / "logs"

    def app(self, *, telegram=False, whatsapp=False):
        credentials = (
            WhatsAppSettings("test-token", "test-id", "test-secret", "test-verify", "v25.0")
            if whatsapp else WhatsAppSettings("", "", "", "", "v25.0")
        )
        return create_app(Settings(self.logs, self.dist, telegram, credentials))

    def test_web_routes_and_isolated_chat_session(self):
        session = str(uuid4())
        with patch.object(chat, "reply", new_callable=AsyncMock) as reply:
            reply.return_value = "Visit the official source."
            with TestClient(self.app()) as client:
                self.assertEqual(client.get("/api/health").json()["telegram"], "disabled")
                self.assertEqual(client.get("/whatsapp").status_code, 503)
                self.assertIn("<title>Sahaya</title>", client.get("/simulator").text)
                self.assertEqual(client.get("/api/missing").status_code, 404)
                self.assertEqual(client.post("/api/chat", json={"session_id": "invalid"}).status_code, 422)
                self.assertEqual(
                    client.post("/api/calls/offer", json={"type": "offer", "sdp": "invalid"}).status_code,
                    422,
                )
                self.assertEqual(client.delete("/api/calls/unknown-peer").status_code, 204)
                response = client.post("/api/chat", json={"session_id": session, "message": " Test prompt "})
                self.assertEqual(response.json(), {"reply": "Visit the official source."})
            reply.assert_awaited_once_with(f"web:{session}", "Test prompt")
        web_log = (self.logs / "web.log").read_text(encoding="utf-8")
        self.assertIn("Browser chat message received", web_log)
        self.assertNotIn("Test prompt", web_log)

    def test_model_error_logs_safe_provider_reason(self):
        error = RuntimeError("Provider details contain sensitive information")
        error.code = 403
        error.details = {"error": {"details": [{"reason": "BILLING_DISABLED"}]}}
        with patch.object(chat, "_get_client", side_effect=error):
            with TestClient(self.app()) as client:
                response = client.post("/api/chat", json={
                    "session_id": str(uuid4()), "message": "Question about a lost NIC"
                })
                self.assertEqual(response.json(), {"reply": chat.FALLBACK_REPLY})
        web_log = (self.logs / "web.log").read_text(encoding="utf-8")
        self.assertIn("code=403, reason=BILLING_DISABLED", web_log)
        self.assertNotIn("sensitive information", web_log)

    def test_whatsapp_authentication_and_shared_chat_dispatch(self):
        delivered = Event()

        async def send(payload):
            if payload.get("type") == "text":
                delivered.set()

        message = {"id": "test-message", "from": "test-sender", "type": "text", "text": {"body": "Hello"}}
        body = {"object": "whatsapp_business_account", "entry": [{"changes": [
            {"field": "messages", "value": {"messages": [message]}},
        ]}]}
        payload = json.dumps(body).encode()
        digest = hmac.new(b"test-secret", payload, hashlib.sha256).hexdigest()
        with (
            patch.object(chat, "reply", new_callable=AsyncMock) as reply,
            patch.object(WhatsApp, "_graph_post", side_effect=send)
        ):
            reply.return_value = "Hello from Sahaya."
            with TestClient(self.app(whatsapp=True)) as client:
                self.assertEqual(client.post("/whatsapp", content=payload).status_code, 403)
                verification = client.get("/whatsapp", params={
                    "hub.mode": "subscribe", "hub.verify_token": "test-verify", "hub.challenge": "test-challenge"
                })
                self.assertEqual(verification.text, "test-challenge")
                signed = client.post("/whatsapp", content=payload, headers={"x-hub-signature-256": f"sha256={digest}"})
                self.assertEqual(signed.json(), {"status": "ok"})
                self.assertTrue(delivered.wait(2), "Signed webhook did not dispatch a reply")
            reply.assert_awaited_once_with("whatsapp:test-sender", "Hello")

    def test_telegram_starts_and_stops_with_fastapi(self):
        adapter = SimpleNamespace(start=AsyncMock(), close=AsyncMock())
        telegram = SimpleNamespace(Telegram=lambda: adapter)
        with patch.dict(sys.modules, {"app.channels.telegram": telegram}):
            with TestClient(self.app(telegram=True)) as client:
                self.assertEqual(client.get("/api/health").json()["telegram"], "ready")
                adapter.start.assert_awaited_once()
            adapter.close.assert_awaited_once()
