import unittest

from app.services import chat
from eval import run_eval

OPTIONS = [{"record_id": "driving_licence_new", "service": "Get a driving licence for the first time"},
           {"record_id": "driving_licence_renewal", "service": "Renew a driving licence"}]


class GroundingGuardTests(unittest.TestCase):
    def test_source_without_a_record_is_ungrounded(self):
        made_up = "Steps: ...\nSource: Motor Traffic Department — https://www.rmv.gov.lk\n✅ Approved by Sahaya officer"
        self.assertTrue(chat._ungrounded({"options": OPTIONS}, made_up))
        self.assertTrue(chat._ungrounded({"options": OPTIONS}, "Steps ... ✅ Approved by Sahaya officer"))

    def test_question_or_found_record_is_fine(self):
        self.assertFalse(chat._ungrounded({"options": OPTIONS}, "Is this your first licence or a renewal?"))
        found = {"options": OPTIONS, "service": {"record_id": "driving_licence_new"}}
        self.assertFalse(chat._ungrounded(found, "Source: DMT — https://dmt.gov.lk/x\n✅ Approved by Sahaya officer"))
        self.assertFalse(chat._ungrounded({}, "Source: DMT — https://dmt.gov.lk/x"))

    def test_which_one_lists_the_options(self):
        text = chat._which_one(OPTIONS)
        self.assertIn("1. Get a driving licence for the first time", text)
        self.assertIn("2. Renew a driving licence", text)


class EvalCheckTests(unittest.TestCase):
    def test_fee_found_next_to_sinhala_letters(self):
        self.assertTrue(run_eval.facts_ok(["2,800"], "රු. 2,800ක් (එදිනම සේවාව)"))
        self.assertTrue(run_eval.facts_ok(["1,000"], "Rs. 1000 for a new card"))
        self.assertFalse(run_eval.facts_ok(["1,000"], "Rs. 10,000"))

    def test_script(self):
        self.assertTrue(run_eval.script_ok("si", "ඔබේ හැඳුනුම්පත නැති වුණා නම් NIC"))
        self.assertFalse(run_eval.script_ok("si", "Your NIC was lost"))
        self.assertTrue(run_eval.script_ok("singlish", "mage NIC eka nathi una"))


if __name__ == "__main__":
    unittest.main()
