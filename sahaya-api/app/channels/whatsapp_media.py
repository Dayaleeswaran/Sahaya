"""Download WhatsApp images and upload generated PDFs through Meta's media API."""

import base64
import hashlib
import hmac
import re

import aiohttp
from loguru import logger
from yarl import URL

from app.services.vision.errors import VisionError
from app.services.vision.workflow import MAX_IMAGE_BYTES
from app.settings import WhatsAppSettings

log = logger.bind(service="whatsapp")

IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
_DOWNLOAD_HOSTS = frozenset({"graph.facebook.com", "lookaside.fbsbx.com", "lookaside.facebook.com"})
_DOWNLOAD_ERROR = "WhatsApp couldn't download that image. Please send it again."
_UPLOAD_ERROR = "WhatsApp couldn't attach the PDF. Please try again or use Sahaya on the web."
_IMAGE_LIMIT = "That image is too large. Please send an image of 5 MB or less."


def _media_url(value: str) -> URL:
    """Accept short-lived media URLs from trusted Meta hosts only."""
    try:
        url = URL(value, encoded=True)
        if (
            url.scheme == "https" and url.raw_host in _DOWNLOAD_HOSTS
            and url.port == 443 and url.raw_user is None and url.raw_password is None
            and not url.fragment
        ):
            return url
    except (TypeError, ValueError):
        pass
    log.warning("Rejected an unexpected WhatsApp media host or URL")
    raise VisionError(_DOWNLOAD_ERROR, 502)


def _check_hash(data: bytes, expected: str | None) -> None:
    if not expected:
        return
    digest = hashlib.sha256(data)
    if re.fullmatch(r"[a-fA-F0-9]{64}", expected):
        actual = digest.hexdigest()
        candidate = expected.lower()
    else:
        actual = base64.b64encode(digest.digest()).decode().rstrip("=")
        candidate = expected.rstrip("=")
    if not hmac.compare_digest(actual.encode(), candidate.encode()):
        log.warning("WhatsApp media integrity check failed")
        raise VisionError(_DOWNLOAD_ERROR, 502)


class WhatsAppMedia:
    def __init__(self, settings: WhatsAppSettings, session: aiohttp.ClientSession):
        self._session = session
        self._graph = f"https://graph.facebook.com/{settings.api_version}"
        self._phone_id = settings.phone_number_id
        self._headers = {"Authorization": f"Bearer {settings.token}"}

    async def download_image(self, media_id: str) -> bytes:
        if not isinstance(media_id, str) or not re.fullmatch(r"[0-9]{1,64}", media_id):
            raise VisionError(_DOWNLOAD_ERROR, 400)
        try:
            async with self._session.get(
                f"{self._graph}/{media_id}",
                params={"phone_number_id": self._phone_id},
                headers=self._headers,
                allow_redirects=False,
            ) as response:
                if response.status != 200:
                    log.warning("WhatsApp media lookup failed (HTTP {})", response.status)
                    raise VisionError(_DOWNLOAD_ERROR, 502)
                metadata = await response.json()
            if not isinstance(metadata, dict):
                raise VisionError(_DOWNLOAD_ERROR, 502)
            if metadata.get("mime_type") not in IMAGE_TYPES:
                raise VisionError("Please send a JPEG, PNG, or WebP image.", 415)
            if int(metadata.get("file_size") or 0) > MAX_IMAGE_BYTES:
                raise VisionError(_IMAGE_LIMIT, 413)

            url = _media_url(metadata.get("url", ""))
            async with self._session.get(url, headers=self._headers, allow_redirects=False) as response:
                if response.status != 200:
                    log.warning("WhatsApp media download failed (HTTP {})", response.status)
                    raise VisionError(_DOWNLOAD_ERROR, 502)
                if (response.content_length or 0) > MAX_IMAGE_BYTES:
                    raise VisionError(_IMAGE_LIMIT, 413)
                data = bytearray()
                async for chunk in response.content.iter_chunked(64 * 1024):
                    if len(data) + len(chunk) > MAX_IMAGE_BYTES:
                        raise VisionError(_IMAGE_LIMIT, 413)
                    data.extend(chunk)
            if not data:
                raise VisionError(_DOWNLOAD_ERROR, 502)
            image = bytes(data)
            _check_hash(image, metadata.get("sha256"))
            return image
        except (aiohttp.ClientError, TypeError, ValueError, TimeoutError) as error:
            log.warning("WhatsApp media download failed ({})", type(error).__name__)
            raise VisionError(_DOWNLOAD_ERROR, 502) from None

    async def upload_pdf(self, data: bytes, filename: str) -> str:
        body = aiohttp.FormData()
        body.add_field("messaging_product", "whatsapp")
        body.add_field("file", data, filename=filename, content_type="application/pdf")
        try:
            async with self._session.post(
                f"{self._graph}/{self._phone_id}/media",
                data=body,
                headers=self._headers,
                allow_redirects=False,
            ) as response:
                if response.status != 200:
                    log.warning("WhatsApp PDF upload failed (HTTP {})", response.status)
                    raise VisionError(_UPLOAD_ERROR, 502)
                metadata = await response.json()
            media_id = metadata.get("id") if isinstance(metadata, dict) else None
            if isinstance(media_id, str) and re.fullmatch(r"[0-9]{1,64}", media_id):
                return media_id
            raise VisionError(_UPLOAD_ERROR, 502)
        except (aiohttp.ClientError, ValueError, TimeoutError) as error:
            log.warning("WhatsApp PDF upload failed ({})", type(error).__name__)
            raise VisionError(_UPLOAD_ERROR, 502) from None
