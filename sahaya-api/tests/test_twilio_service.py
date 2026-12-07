import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from xml.etree import ElementTree

from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from app.channels import twilio
from app.entrypoints.twilio import create_app
from app.settings import TwilioSettings

SETTINGS = TwilioSettings("AC" + "1" * 32, "test-auth-token", "https://voice.example.test")
PUBLIC_MEDIA = "wss://voice.example.test/twilio/media"


class TwilioServiceTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("app.services.voice.gemini.keep_warm", new_callable=AsyncMock))
        self.client = self.enterContext(TestClient(create_app(SETTINGS, enabled=True, log_dir=directory)))
        self.signer = RequestValidator(SETTINGS.auth_token)

    def test_incoming_call_requires_a_signed_request_and_returns_stream_twiml(self):
        form = {"AccountSid": SETTINGS.account_sid, "CallSid": "CA" + "2" * 32}
        path = "/twilio/voice"
        url = SETTINGS.public_base_url + path
        signature = self.signer.compute_signature(url, form)
        self.assertEqual(self.client.get("/health").json()["state"], "ready")
        self.assertEqual(self.client.post(path, data=form).status_code, 403)
        self.assertEqual(self.client.post(path, data={**form, "CallSid": "changed"}, headers={
            "x-twilio-signature": signature,
        }).status_code, 403)

        response = self.client.post(path, data=form, headers={"x-twilio-signature": signature})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ElementTree.fromstring(response.text).find("./Connect/Stream").attrib["url"], PUBLIC_MEDIA)
        self.assertEqual(self.client.post("/api/chat").status_code, 404)
        self.assertEqual(self.client.get("/whatsapp").status_code, 404)

    def test_media_rejects_bad_signature_before_audio_pipeline(self):
        with patch("app.services.voice.pipeline.run_bot", new_callable=AsyncMock) as pipeline:
            with self.assertRaises(WebSocketDisconnect) as error:
                with self.client.websocket_connect("/twilio/media", headers={"x-twilio-signature": "invalid"}):
                    self.fail("Unauthenticated websocket accepted")
        self.assertEqual(error.exception.code, 1008)
        pipeline.assert_not_awaited()

    def test_signed_media_uses_the_shared_voice_pipeline(self):
        signature = self.signer.compute_signature(SETTINGS.public_base_url + "/twilio/media/", {})
        with patch("app.services.voice.pipeline.run_bot", new_callable=AsyncMock) as pipeline:
            with self.client.websocket_connect("/twilio/media", headers={"x-twilio-signature": signature}) as ws:
                ws.send_json({"event": "connected", "protocol": "Call", "version": "1.0.0"})
                ws.send_json({"event": "start", "start": {"streamSid": "MZtest", "callSid": "CAtest"}})
                self.assertEqual(ws.receive()["code"], 1000)
        pipeline.assert_awaited_once()
        transport, arguments = pipeline.await_args.args
        self.assertIsInstance(transport, twilio.FastAPIWebsocketTransport)
        self.assertEqual(arguments.call_data.stream_id, "MZtest")
        self.assertEqual(arguments.call_data.call_id, "CAtest")
        self.assertFalse(arguments.handle_sigint)

    def test_outbound_dial_targets_the_same_media_service(self):
        with patch.object(twilio.requests, "post") as provider:
            twilio.dial(SETTINGS, "+12025550100", "+12025550101")
        provider.assert_called_once()
        request = provider.call_args.kwargs
        self.assertEqual(request["auth"], (SETTINGS.account_sid, SETTINGS.auth_token))
        self.assertEqual(request["data"]["To"], "+12025550101")
        self.assertEqual(ElementTree.fromstring(request["data"]["Twiml"]).find("./Connect/Stream").attrib["url"], PUBLIC_MEDIA)
