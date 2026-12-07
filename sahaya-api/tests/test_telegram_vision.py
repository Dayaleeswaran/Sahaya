import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from app.channels.telegram import Telegram
from app.channels.vision import VisionReply
from app.services.vision.privacy import MAX_IMAGE_BYTES


class TelegramVisionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.adapter = Telegram.__new__(Telegram)
        self.adapter.client = SimpleNamespace(iter_download=Mock(), send_file=AsyncMock())
        self.adapter._answer = AsyncMock()

    def photo(self, caption, size=12):
        return SimpleNamespace(
            chat_id=7,
            raw_text=caption,
            reply=AsyncMock(),
            message=SimpleNamespace(photo=True, media=object(), file=SimpleNamespace(mime_type="image/jpeg", size=size)),
        )

    async def test_uncaptioned_photo_is_not_downloaded(self):
        event = self.photo("")
        await self.adapter._handle_message(event)
        self.adapter.client.iter_download.assert_not_called()
        self.assertIn("/explain", event.reply.await_args.args[0])

    async def test_captioned_photo_is_streamed_to_shared_service(self):
        async def chunks(*_args, **_kwargs):
            yield b"first"
            yield b"second"

        self.adapter.client.iter_download.side_effect = chunks
        event = self.photo("/explain ta")
        with patch("app.channels.vision.explain_letter", return_value={"summary": "Sample explanation"}) as analyze:
            await self.adapter._handle_message(event)
        analyze.assert_awaited_once_with(b"firstsecond", "ta")
        self.assertIn("Sample explanation", event.reply.await_args.args[0])

    async def test_stream_stops_when_size_limit_is_exceeded(self):
        async def chunks(*_args, **_kwargs):
            yield b"a" * MAX_IMAGE_BYTES
            yield b"b"
            self.fail("Telegram continued downloading an oversized image")

        self.adapter.client.iter_download.side_effect = chunks
        event = self.photo("/explain")
        with patch("app.channels.vision.explain_letter") as analyze:
            await self.adapter._handle_message(event)
        analyze.assert_not_called()
        self.assertIn("5 MB", event.reply.await_args.args[0])

    async def test_form_command_returns_pdf_and_regular_chat_is_preserved(self):
        event = SimpleNamespace(
            chat_id=7,
            raw_text="/prefill nic_lost\nname_en_given=Sample",
            reply=AsyncMock(),
            message=SimpleNamespace(file=None, photo=None, document=None, voice=None, audio=None, geo=None),
        )
        with patch(
            "app.channels.telegram.respond_to_form",
            return_value=VisionReply("Review sheet", b"%PDF-test", "sample.pdf"),
        ):
            await self.adapter._handle_message(event)
        args = self.adapter.client.send_file.await_args.args
        self.assertEqual(args[0], 7)
        self.assertEqual(args[1].getvalue(), b"%PDF-test")
        self.assertEqual(args[1].name, "sample.pdf")

        event.raw_text = "Where is my local office?"
        await self.adapter._handle_message(event)
        self.adapter._answer.assert_awaited_once_with(event, event.raw_text)
