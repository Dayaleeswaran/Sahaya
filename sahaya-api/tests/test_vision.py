import io
import tempfile
import unittest
from base64 import b64decode
from pathlib import Path
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app
from app.services.vision.documents import DocumentCheckSchema
from app.services.vision.letters import LetterExplanationSchema
from app.settings import Settings, WhatsAppSettings


def sample_image() -> bytes:
    image = io.BytesIO()
    Image.new("RGB", (32, 32), color="white").save(image, "PNG")
    return image.getvalue()


class VisionApiTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("app.main.voice.keep_warm"))
        self.enterContext(patch.dict("os.environ", {"SAHAYA_VISION_DATA_DIR": str(root / "vision")}))
        self.root = root
        settings = Settings(root / "logs", root / "dist", False, WhatsAppSettings("", "", "", "", ""))
        self.client = self.enterContext(TestClient(create_app(settings)))

    def test_letter_and_document_uploads_return_masked_results(self):
        image = ("images", ("synthetic.png", sample_image(), "image/png"))
        result = LetterExplanationSchema(summary="Sample 951234567V", deadline="", action="Read it", quote="")
        with patch("app.services.vision.letters.generate", return_value=result) as model:
            response = self.client.post("/api/vision/letter", files=[image], data={"lang": "ta"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["summary"], "Sample 95*****67V")
            self.assertIn("Tamil", model.await_args.args[0][0])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

        result = DocumentCheckSchema.model_validate({"items": [
            {"number": 1, "status": "present", "reason": ""},
            {"number": 2, "status": "retake", "reason": "Blurry 951234567V"},
            {"number": 999, "status": "missing", "reason": "Unknown"},
        ]})
        with patch("app.services.vision.documents.generate", return_value=result):
            response = self.client.post("/api/vision/check", files=[image, image], data={"service_id": "nic_lost"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["present"])
        self.assertIn("95*****67V", response.json()["retake"][0]["reason"])
        self.assertNotIn("Unknown", response.text)

    def test_rejects_bad_files_without_calling_gemini(self):
        with patch("app.services.vision.letters.generate") as model:
            invalid = self.client.post("/api/vision/letter", files={"images": ("fake.png", b"not PNG", "image/png")})
            too_large = self.client.post("/api/vision/letter", files={
                "images": ("large.png", b"x" * (5 * 1024 * 1024 + 1), "image/png")
            })
        self.assertEqual(invalid.status_code, 415)
        self.assertEqual(too_large.status_code, 413)
        model.assert_not_called()
        pending = self.client.post("/api/vision/check", data={"service_id": "business_registration"},
                                   files={"images": ("synthetic.png", sample_image(), "image/png")})
        self.assertEqual(pending.status_code, 422)

    def test_template_and_review_sheet_are_distinct_pdf_downloads(self):
        request = {"service_id": "nic_lost", "fields": {"name_en_given": "Sample Citizen"}}
        response = self.client.post("/api/vision/prefill", json=request)
        self.assertEqual(response.headers["X-Sahaya-PDF-Kind"], "review-sheet")
        with pymupdf.open(stream=response.content, filetype="pdf") as pdf:
            self.assertIn("review sheet", pdf[0].get_text().lower())
            self.assertIn("Sample Citizen", pdf[0].get_text())
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        browser = self.client.post("/api/vision/prefill", json=request, headers={"Accept": "application/json"})
        self.assertEqual(browser.json()["kind"], "review-sheet")
        self.assertTrue(b64decode(browser.json()["pdf"]).startswith(b"%PDF"))
        self.assertEqual(browser.headers["Cache-Control"], "no-store")

        templates = self.root / "vision" / "forms"
        templates.mkdir(parents=True)
        with pymupdf.open() as template:
            for _ in range(3):
                template.new_page()
            template.save(templates / "drp-form-b.pdf")
        response = self.client.post("/api/vision/prefill", json=request)
        self.assertEqual(response.headers["X-Sahaya-PDF-Kind"], "filled-form")
        with pymupdf.open(stream=response.content, filetype="pdf") as pdf:
            self.assertEqual(len(pdf), 3)
            self.assertIn("Sample Citizen", pdf[0].get_text())
