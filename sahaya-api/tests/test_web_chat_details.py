import inspect
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import create_app
from app.services import chat
from app.settings import WebSettings

SERVICE = {"found": True, "record_id": "nic_lost", "service": "Replace a lost NIC", "documents": ["Police report"],
           "approval": "Approved by Sahaya officer"}
OPTIONS = {"found": True, "options": [{"record_id": "nic_lost", "service": "Lost NIC"},
                                       {"record_id": "nic_damaged", "service": "Damaged NIC"}]}
OFFICE = {"found": True, "office": "Kelaniya Divisional Secretariat", "phone": "011 291 0000"}


class RecordingToolsTests(unittest.IsolatedAsyncioTestCase):
    def test_model_sees_the_same_tool_names_and_parameters(self):
        search, office = chat._recording_tools({})
        self.assertEqual(search.__name__, "search_gov_kb")
        self.assertEqual(office.__name__, "find_office")
        self.assertEqual(inspect.signature(search), inspect.signature(chat.search_gov_kb))
        self.assertEqual(inspect.signature(office), inspect.signature(chat.find_office))
        self.assertEqual(search.__doc__, chat.search_gov_kb.__doc__)

    async def test_found_service_office_and_options_are_recorded(self):
        details = {}
        with patch.object(chat, "search_gov_kb", new=AsyncMock(side_effect=[OPTIONS, SERVICE])), \
                patch.object(chat, "find_office", new=AsyncMock(return_value=OFFICE)):
            search, office = chat._recording_tools(details)
            self.assertEqual(await search("lost NIC"), OPTIONS)
            self.assertEqual(details, {"options": OPTIONS["options"]})
            await search("lost NIC replacement")
            await office("Kelaniya")
        self.assertEqual(details, {"service": SERVICE, "office": OFFICE})  # the answer replaces the question

    async def test_nothing_found_records_nothing(self):
        details = {}
        with patch.object(chat, "search_gov_kb", new=AsyncMock(return_value={"found": False, "source": None})), \
                patch.object(chat, "find_office", new=AsyncMock(return_value={"found": False})):
            search, office = chat._recording_tools(details)
            await search("weather")
            await office("nowhere")
        self.assertEqual(details, {})


class WebChatDetailsTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("app.services.voice.gemini.keep_warm", new_callable=AsyncMock))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "dist").mkdir()
        (root / "dist" / "index.html").write_text("<title>Sahaya</title>", encoding="utf-8")
        self.settings = WebSettings(root / "logs", root / "dist", True)

    def test_chat_response_carries_details_only_when_found(self):
        async def fake_reply(user_id, text, extra_tools=None, details=None):
            if "NIC" in text:
                details["service"] = SERVICE
            return "Here is what to bring."

        with patch.object(chat, "reply", side_effect=fake_reply), TestClient(create_app(self.settings)) as client:
            body = client.post("/api/chat", json={"session_id": str(uuid4()), "message": "lost NIC"}).json()
            self.assertEqual(body, {"reply": "Here is what to bring.", "details": {"service": SERVICE}})
            body = client.post("/api/chat", json={"session_id": str(uuid4()), "message": "hello"}).json()
            self.assertEqual(body, {"reply": "Here is what to bring."})


if __name__ == "__main__":
    unittest.main()
