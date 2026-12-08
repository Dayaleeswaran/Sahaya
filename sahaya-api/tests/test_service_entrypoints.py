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

from app.channels.whatsapp import WhatsApp, WhatsAppClient
from app.entrypoints import telegram, whatsapp
from app.main import create_app
from app.services import chat
from app.settings import WebSettings, WhatsAppSettings


class ServiceEntrypointTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("app.services.voice.gemini.keep_warm", new_callable=AsyncMock))
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        self.dist = self.root / "dist"
        self.dist.mkdir()
        (self.dist / "index.html").write_text("<title>Sahaya</title>", encoding="utf-8")
        self.logs = self.root / "logs"

    def app(self, *, enabled=True):
        return create_app(WebSettings(self.logs, self.dist, enabled))

    def test_web_routes_and_isolated_chat_session(self):
        session = str(uuid4())
        with patch.object(chat, "reply", new_callable=AsyncMock) as reply:
            reply.return_value = "Visit the official source."
            with TestClient(self.app()) as client:
                self.assertEqual(client.get("/api/health").json(), {"status": "ok", "service": "api", "state": "ready"})
                self.assertEqual(client.get("/whatsapp").status_code, 404)
                self.assertEqual(client.post("/twilio/voice").status_code, 405)
                self.assertIn("<title>Sahaya</title>", client.get("/assistant").text)
                redirect = client.get("/simulator?mode=call", follow_redirects=False)
                self.assertEqual(redirect.status_code, 308)
                self.assertEqual(redirect.headers["location"], "/assistant?mode=call")
                self.assertEqual(client.get("/api/missing").status_code, 404)
                self.assertEqual(client.post("/api/chat", json={"session_id": "invalid"}).status_code, 422)
                self.assertEqual(
                    client.post("/api/calls/offer", json={"type": "offer", "sdp": "invalid"}).status_code,
                    422,
                )
                self.assertEqual(client.delete("/api/calls/unknown-peer").status_code, 204)
                response = client.post("/api/chat", json={"session_id": session, "message": " Test prompt "})
                self.assertEqual(response.json(), {"reply": "Visit the official source."})
            reply.assert_awaited_once_with(f"web:{session}", "Test prompt", details={})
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
            settings = WhatsAppSettings("test-token", "test-id", "test-secret", "test-verify", "v25.0")
            with TestClient(whatsapp.create_app(settings, enabled=True, log_dir=self.logs)) as client:
                self.assertEqual(client.get("/health").json()["state"], "ready")
                self.assertEqual(client.post("/api/chat").status_code, 404)
                self.assertEqual(client.post("/whatsapp", content=payload).status_code, 403)
                verification = client.get("/whatsapp", params={
                    "hub.mode": "subscribe", "hub.verify_token": "test-verify", "hub.challenge": "test-challenge"
                })
                self.assertEqual(verification.text, "test-challenge")
                signed = client.post("/whatsapp", content=payload, headers={"x-hub-signature-256": f"sha256={digest}"})
                self.assertEqual(signed.json(), {"status": "ok"})
                self.assertTrue(delivered.wait(2), "Signed webhook did not dispatch a reply")
            reply.assert_awaited_once_with("whatsapp:test-sender", "Hello")

    def test_whatsapp_dispatches_incoming_calls_to_the_shared_pipeline(self):
        handled = Event()
        connection = object()

        async def accept_call(request, on_connected):
            call = request.entry[0].changes[0].value.calls[0]
            await on_connected(connection, call)
            handled.set()

        call = {
            "id": "mock-call", "from": "12025550100", "to": "12025550101",
            "event": "connect", "timestamp": "1", "direction": "inbound",
            "session": {"sdp": "synthetic offer", "sdp_type": "offer"},
        }
        body = {"object": "whatsapp_business_account", "entry": [{"id": "account", "changes": [{
            "field": "calls", "value": {
                "messaging_product": "whatsapp",
                "metadata": {"display_phone_number": "12025550101", "phone_number_id": "test-id"},
                "contacts": [],
                "calls": [call],
            },
        }]}]}
        payload = json.dumps(body).encode()
        digest = hmac.new(b"test-secret", payload, hashlib.sha256).hexdigest()
        settings = WhatsAppSettings("test-token", "test-id", "test-secret", "test-verify", "v25.0")

        with (
            patch.object(WhatsAppClient, "handle_webhook_request", side_effect=accept_call),
            patch("app.services.voice.pipeline.run_webrtc", new_callable=AsyncMock) as pipeline,
            TestClient(whatsapp.create_app(settings, enabled=True, log_dir=self.logs)) as client,
        ):
            response = client.post("/whatsapp", content=payload, headers={"x-hub-signature-256": f"sha256={digest}"})
            self.assertEqual(response.json(), {"status": "ok"})
            self.assertTrue(handled.wait(2), "Signed call webhook did not enter the voice pipeline")
            pipeline.assert_awaited_once()
            runner = pipeline.await_args.args[0]
            self.assertIs(runner.webrtc_connection, connection)
            self.assertEqual(runner.body.id, "mock-call")
            self.assertFalse(runner.handle_sigint)

    def test_telegram_starts_and_stops_without_the_web_api(self):
        adapter = SimpleNamespace(start=AsyncMock(), close=AsyncMock())
        channel = SimpleNamespace(Telegram=lambda: adapter)
        with patch.dict(sys.modules, {"app.channels.telegram": channel}):
            with TestClient(telegram.create_app(enabled=True, log_dir=self.logs)) as client:
                self.assertEqual(client.get("/health").json()["state"], "ready")
                self.assertEqual(client.get("/assistant").status_code, 404)
                adapter.start.assert_awaited_once()
            adapter.close.assert_awaited_once()
        self.assertTrue((self.logs / "telegram.log").is_file())
        self.assertFalse((self.logs / "api.log").exists())

    def test_disabled_services_do_not_start_channel_connections(self):
        for app in (
            telegram.create_app(enabled=False, log_dir=self.logs),
            whatsapp.create_app(enabled=False, log_dir=self.logs),
        ):
            with TestClient(app) as client:
                health = client.get("/health")
                self.assertEqual(health.status_code, 503)
                self.assertEqual(health.json()["state"], "disabled")
        with TestClient(self.app(enabled=False)) as client:
            self.assertEqual(client.get("/api/health").status_code, 503)
            self.assertEqual(client.get("/assistant").status_code, 404)
