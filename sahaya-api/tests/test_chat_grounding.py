import unittest

from app.services import chat
from eval import run_eval

OPTIONS = [{"record_id": "driving_licence_new", "service": "Get a driving licence for the first time"},
           {"record_id": "driving_licence_renewal", "service": "Renew a driving licence"}]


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
