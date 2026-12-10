import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import create_app
from app.routes import officer
from app.services import kb
from app.settings import WebSettings

PASSWORD = "correct horse battery staple"


class OfficerTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("app.services.voice.gemini.keep_warm", new_callable=AsyncMock))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (root / "dist").mkdir()
        (root / "dist" / "index.html").write_text("<title>Sahaya</title>", encoding="utf-8")
        records = root / "records.json"
        shutil.copy(kb.RECORDS_FILE, records)
        self.records, self.audit = records, root / "audit.jsonl"
        self.enterContext(patch.object(kb, "RECORDS_FILE", records))
        self.enterContext(patch.object(officer, "AUDIT_FILE", self.audit))
        self.enterContext(patch.object(kb, "_records", None))
        self.enterContext(patch.dict("os.environ", {"OFFICER_PASSWORD": PASSWORD}))
        officer._failures.clear()
        self.client = self.enterContext(TestClient(create_app(WebSettings(root / "logs", root / "dist", True))))

    def auth(self):
        token = self.client.post("/api/officer/login", json={"password": PASSWORD}).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def saved(self, record_id):
        return next(r for r in json.loads(self.records.read_text(encoding="utf-8")) if r["id"] == record_id)

    def fields(self, record_id, **changes):
        record = self.client.get(f"/api/officer/records/{record_id}", headers=self.auth()).json()
        return {**{k: record.get(k) for k in officer.EDITABLE}, **changes}

    def test_switched_off_without_password(self):
        with patch.dict("os.environ", {"OFFICER_PASSWORD": ""}):
            self.assertEqual(self.client.get("/api/officer/status").json(), {"enabled": False})
            self.assertEqual(self.client.post("/api/officer/login", json={"password": "x"}).status_code, 503)
            self.assertEqual(self.client.get("/api/officer/records").status_code, 503)

    def test_sign_in_token_and_rate_limit(self):
        self.assertEqual(self.client.get("/api/officer/records").status_code, 401)
        self.assertEqual(self.client.get("/api/officer/records", headers={"Authorization": "Bearer forged.token"}).status_code, 401)
        self.assertEqual(len(self.client.get("/api/officer/records", headers=self.auth()).json()), 16)
        expired = officer.make_token(hours=-1)
        self.assertEqual(self.client.get("/api/officer/records", headers={"Authorization": f"Bearer {expired}"}).status_code, 401)
        for _ in range(officer.LOGIN_LIMIT):
            self.assertEqual(self.client.post("/api/officer/login", json={"password": "wrong"}).status_code, 401)
        self.assertEqual(self.client.post("/api/officer/login", json={"password": PASSWORD}).status_code, 429)

    def test_edit_makes_approved_record_a_draft_then_approve_again(self):
        headers = self.auth()
        self.assertEqual(self.saved("nic_lost")["status"], "approved")
        body = self.fields("nic_lost", fees="Rs. 1,500 (test)")
        edited = self.client.put("/api/officer/records/nic_lost", json=body, headers=headers).json()
        self.assertEqual((edited["status"], edited["fees"]), ("draft", "Rs. 1,500 (test)"))
        self.assertNotIn("verified_by", self.saved("nic_lost"))

        approved = self.client.post("/api/officer/records/nic_lost/approve", headers=headers).json()
        self.assertEqual((approved["status"], approved["verified_by"]), ("approved", "Sahaya officer"))
        public = self.client.get("/api/officer/records/nic_lost/public", headers=headers).json()
        self.assertEqual(public["approval"], "Approved by Sahaya officer")

        audit = [json.loads(line) for line in self.audit.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(a["action"], a["record"]) for a in audit], [("edit", "nic_lost"), ("approve", "nic_lost")])
        self.assertEqual(audit[0]["changed"], ["fees"])
        self.assertTrue(all(a["by"] == "Sahaya officer" for a in audit))

    def test_cached_records_reload_after_another_process_replaces_the_file(self):
        cached = kb.load_records()
        replacement = [
            {**record, "fees": "Rs. 1,500 (test)"} if record["id"] == "nic_lost" else record
            for record in cached
        ]
        kb.write_atomic(self.records, json.dumps(replacement, ensure_ascii=False).encode("utf-8"))

        self.assertIsNot(kb.load_records(), cached)
        self.assertEqual(kb.get_record("nic_lost")["fees"], "Rs. 1,500 (test)")

    def test_rules_unofficial_form_link_and_missing_source(self):
        headers = self.auth()
        bad = self.fields("nic_lost", forms=[{"name": "Form", "url": "https://drp-gov.lk.example.com/form.pdf"}])
        response = self.client.put("/api/officer/records/nic_lost", json=bad, headers=headers)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.saved("nic_lost")["status"], "approved")  # nothing saved

        new = self.client.post("/api/officer/records", headers=headers, json={
            "service": "Test service", "applies_when": "Testing", "steps": ["Step"], "documents": ["Doc"]}).json()
        self.assertEqual((new["id"], new["status"]), ("test_service", "needs_source"))
        self.assertEqual(self.client.post("/api/officer/records/test_service/approve", headers=headers).status_code, 409)

    def test_internal_record_ids_are_not_shown_to_citizens(self):
        ids = {r["id"] for r in kb.load_records()}
        for record in kb.load_records():
            kb.validate_record(record, ids)  # the shipped records name other services in words

        body = self.fields("nic_lost", applies_when="The NIC is lost. (For a damaged card, see nic_damaged.)")
        response = self.client.put("/api/officer/records/nic_lost", json=body, headers=self.auth())
        self.assertEqual(response.status_code, 422)
        self.assertIn("nic_damaged", response.json()["detail"])
        self.assertEqual(self.saved("nic_lost")["status"], "approved")  # nothing saved

        ok = self.fields("nic_lost", applies_when="The NIC is lost. (A damaged card is a different service.)")
        self.assertEqual(self.client.put("/api/officer/records/nic_lost", json=ok, headers=self.auth()).status_code, 200)

    def test_draft_from_notice_saves_nothing(self):
        draft = officer.NoticeDraft(service="Renew a licence", applies_when="Expired licence", steps=["Apply"],
                                    documents=["Old licence", "NIC 199562304567"], fees="Rs. 500", processing_time="",
                                    where_to_apply="", keywords=["licence"])
        before = self.records.read_text(encoding="utf-8")
        with patch("app.services.vision.client.generate", new=AsyncMock(return_value=draft)):
            body = self.client.post("/api/officer/draft-from-notice", headers=self.auth(),
                                    json={"text": "Licence renewal notice"}).json()
        self.assertEqual(body["service"], "Renew a licence")
        self.assertIsNone(body["source_url"])
        self.assertNotIn("199562304567", json.dumps(body))
        self.assertEqual(self.records.read_text(encoding="utf-8"), before)
        self.assertEqual(self.client.post("/api/officer/draft-from-notice", headers=self.auth(), json={}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
