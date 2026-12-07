import hashlib
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from app.channels.vision import VisionReply
from app.channels.whatsapp import WhatsApp
from app.channels.whatsapp_media import WhatsAppMedia
from app.services.vision.errors import VisionError
from app.settings import WhatsAppSettings

SETTINGS = WhatsAppSettings("test-token", "101", "test-secret", "test-verify", "v25.0")
MEDIA_ENDPOINT = "https://graph.facebook.com/v25.0/123"
DOWNLOAD_URL = "https://lookaside.fbsbx.com/whatsapp_business/attachments/?token=short"


@asynccontextmanager
async def response(*, status=200, payload=None, chunks=()):
    async def iter_chunked(_):
        for chunk in chunks:
            yield chunk

    yield SimpleNamespace(
        status=status,
        content_length=None,
        content=SimpleNamespace(iter_chunked=iter_chunked),
        json=AsyncMock(return_value=payload),
    )


class WhatsAppVisionTests(unittest.IsolatedAsyncioTestCase):
    async def test_image_uses_shared_processor_and_replies(self):
        channel = WhatsApp(SETTINGS, Mock())
        channel._graph_post = AsyncMock(return_value=True)
        channel._media = Mock(download_image=AsyncMock(return_value=b"image bytes"))

        async def process(caption, download):
            self.assertEqual(caption, "/explain ta")
            self.assertEqual(await download(), b"image bytes")
            return VisionReply("Letter explanation")

        with patch("app.channels.whatsapp.respond_to_attachment", side_effect=process):
            await channel._handle_message({
                "id": "msg-1", "from": "sender", "type": "image",
                "image": {"id": "123", "caption": "/explain ta"},
            })

        channel._media.download_image.assert_awaited_once_with("123")
        self.assertEqual(channel._graph_post.await_args.args[0]["text"]["body"], "Letter explanation")

    async def test_uncaptioned_image_does_not_download(self):
        channel = WhatsApp(SETTINGS, Mock())
        channel._graph_post = AsyncMock(return_value=True)
        channel._media = Mock(download_image=AsyncMock())
        await channel._handle_message({
            "id": "msg-2", "from": "sender", "type": "image", "image": {"id": "123"},
        })
        channel._media.download_image.assert_not_awaited()
        self.assertIn("/explain", channel._graph_post.await_args.args[0]["text"]["body"])

    async def test_form_replies_with_uploaded_document(self):
        channel = WhatsApp(SETTINGS, Mock())
        channel._graph_post = AsyncMock(return_value=True)
        channel._media = Mock(upload_pdf=AsyncMock(return_value="999"))
        message = {
            "id": "msg-3", "from": "sender", "type": "text",
            "text": {"body": "/prefill nic_lost"},
        }
        with (
            patch(
                "app.channels.whatsapp.respond_to_form",
                return_value=VisionReply("Review sheet", b"%PDF stub", "review.pdf"),
            ) as prefill,
            patch("app.channels.whatsapp.chat.reply", new_callable=AsyncMock) as chat,
        ):
            await channel._handle_message(message)
        prefill.assert_awaited_once_with("/prefill nic_lost")
        chat.assert_not_awaited()
        channel._media.upload_pdf.assert_awaited_once_with(b"%PDF stub", "review.pdf")
        payload = channel._graph_post.await_args.args[0]
        self.assertEqual(payload["type"], "document")
        self.assertEqual(payload["document"], {"id": "999", "filename": "review.pdf", "caption": "Review sheet"})

    async def test_media_download_checks_owner_and_preserves_signed_url(self):
        image = b"sample image content"
        session = Mock()
        session.get.side_effect = [
            response(payload={
                "url": DOWNLOAD_URL, "mime_type": "image/jpeg",
                "file_size": str(len(image)), "sha256": hashlib.sha256(image).hexdigest(),
            }),
            response(chunks=(image,)),
        ]
        result = await WhatsAppMedia(SETTINGS, session).download_image("123")
        self.assertEqual(result, image)
        lookup, download = session.get.call_args_list
        self.assertEqual(lookup.args[0], MEDIA_ENDPOINT)
        self.assertEqual(lookup.kwargs["params"], {"phone_number_id": "101"})
        self.assertEqual(str(download.args[0]), DOWNLOAD_URL)
        for request in (lookup, download):
            self.assertEqual(request.kwargs["headers"], {"Authorization": "Bearer test-token"})
            self.assertFalse(request.kwargs["allow_redirects"])

    async def test_untrusted_media_host_never_receives_token(self):
        for url in (
            "https://lookaside.fbsbx.com.evil.invalid/file",
            "http://lookaside.fbsbx.com/file",
            "https://user@lookaside.fbsbx.com/file",
            "https://lookaside.fbsbx.com:444/file",
        ):
            with self.subTest(url=url):
                session = Mock()
                session.get.side_effect = [response(payload={"url": url, "mime_type": "image/png"})]
                with self.assertRaises(VisionError):
                    await WhatsAppMedia(SETTINGS, session).download_image("123")
                session.get.assert_called_once()
                self.assertEqual(session.get.call_args.args[0], MEDIA_ENDPOINT)

    async def test_media_download_bounds_streamed_size(self):
        session = Mock()
        session.get.side_effect = [
            response(payload={"url": DOWNLOAD_URL, "mime_type": "image/webp"}),
            response(chunks=(b"123", b"456")),
        ]
        with patch("app.channels.whatsapp_media.MAX_IMAGE_BYTES", 5):
            with self.assertRaises(VisionError) as rejected:
                await WhatsAppMedia(SETTINGS, session).download_image("123")
        self.assertEqual(rejected.exception.status, 413)

    async def test_pdf_upload_uses_meta_media_endpoint(self):
        session = Mock()
        session.post.side_effect = [response(payload={"id": "999"})]
        returned = await WhatsAppMedia(SETTINGS, session).upload_pdf(b"%PDF stub", "review.pdf")
        self.assertEqual(returned, "999")
        upload = session.post.call_args
        self.assertEqual(upload.args[0], "https://graph.facebook.com/v25.0/101/media")
        self.assertFalse(upload.kwargs["allow_redirects"])
        multipart = upload.kwargs["data"]()
        chunks = []

        async def write(chunk):
            chunks.append(chunk)

        await multipart.write(SimpleNamespace(write=write))
        wire = b"".join(chunks)
        self.assertIn(b'name="messaging_product"\r\n\r\nwhatsapp', wire)
        self.assertIn(b'name="file"; filename="review.pdf"', wire)
        self.assertIn(b"Content-Type: application/pdf", wire)
        self.assertIn(b"%PDF stub", wire)
