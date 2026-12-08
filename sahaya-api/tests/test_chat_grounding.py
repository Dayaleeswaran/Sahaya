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


class ApprovalLineTests(unittest.TestCase):
    def test_fixed_text_replaces_model_wording(self):
        found = {"service": {"record_id": "birth_certificate_copy", "approval": "Approved by Sahaya officer"}}
        answer = "Steps...\nSource: RGD — https://rgd.gov.lk\n✅ Sahaya officer-al അംഗீகரிக்கப்பட்டது"
        fixed = chat._fix_approval_line(answer, found, "Tanglish")
        self.assertTrue(fixed.endswith(chat.APPROVAL_LINE["Tanglish"]))
        self.assertNotIn("അ", fixed)

    def test_approval_line_without_the_tick_is_fixed(self):
        found = {"service": {"record_id": "death_certificate_copy", "approval": "Approved by Sahaya officer",
                             "source_url": "https://rgd.gov.lk/death"}}
        reworded = ("• Form: https://rgd.gov.lk/f.pdf\n\nSource: RGD — https://rgd.gov.lk/death\n"
                    "சகாய அதிகாரியால் அங்கீகரிக்கப்பட்டது")
        self.assertEqual(chat._fix_approval_line(reworded, found, "Tamil").split("\n")[-2:],
                         ["Source: RGD — https://rgd.gov.lk/death", chat.APPROVAL_LINE["Tamil"]])
        missing = "Source: RGD — https://rgd.gov.lk/death\nDo you want the form? I can send it."
        self.assertEqual(chat._fix_approval_line(missing, found, "English").split("\n"),
                         ["Source: RGD — https://rgd.gov.lk/death", chat.APPROVAL_LINE["English"],
                          "Do you want the form? I can send it."])  # a real line after the source is kept
        self.assertTrue(chat._fix_approval_line("Steps only", found, "English").endswith(chat.APPROVAL_LINE["English"]))

    def test_left_alone_without_an_approved_record(self):
        self.assertEqual(chat._fix_approval_line("Hi\n✅ x", {}, "English"), "Hi\n✅ x")
        self.assertEqual(chat._fix_approval_line("Hi\n✅ x", {"service": {"verification": "draft"}}, "English"),
                         "Hi\n✅ x")


class ScriptTests(unittest.TestCase):
    def test_wrong_script(self):
        self.assertTrue(chat._wrong_script("Tanglish", "Engu விண்ணப்பிக்க (Where to apply):"))
        self.assertTrue(chat._wrong_script("Singlish", "Oyage හැඳුනුම්පත nathi unama"))
        self.assertFalse(chat._wrong_script("Tanglish", "Enga apply pannanum\n✅ Sahaya அதிகாரியால்"))
        self.assertFalse(chat._wrong_script("Tamil", "விண்ணப்பிக்க"))

    def test_rewrite_in_the_wrong_script_is_retried(self):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, MagicMock, patch
        replies = [SimpleNamespace(text="Ungal card tholainjiruchu. Engu விண்ணப்பிக்க: police station."),
                   SimpleNamespace(text="Ungal card tholainjiruchu. Enga apply pannanum: police station.")]
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(side_effect=replies)
        with patch.object(chat, "_get_client", return_value=client):
            out = asyncio.run(chat._match_style("en NIC tholainjiruchu", "Your card is lost. Where to apply: police station."))
        self.assertEqual(out, "Ungal card tholainjiruchu. Enga apply pannanum: police station.")
        self.assertEqual(client.aio.models.generate_content.await_count, 2)


class FormRecordTests(unittest.TestCase):
    def test_resolve_accepts_close_ids_and_falls_back(self):
        from app.services import forms
        self.assertEqual(forms.resolve("nic_lost"), "nic_lost")
        self.assertEqual(forms.resolve(" NIC-lost "), "nic_lost")
        self.assertEqual(forms.resolve("lost_nic_card", "nic_lost"), "nic_lost")   # a guessed id -> last service
        self.assertEqual(forms.resolve("", "birth_certificate_copy"), "birth_certificate_copy")
        self.assertIsNone(forms.forms_of(forms.resolve("made_up"))[0])

    def test_last_service_is_remembered_per_user(self):
        import asyncio
        from unittest.mock import AsyncMock, patch
        found = {"found": True, "record_id": "nic_lost", "service": "Replace a lost NIC"}
        with patch.object(chat, "search_gov_kb", AsyncMock(return_value=found)):
            search, _ = chat._recording_tools({}, "telegram:1")
            asyncio.run(search("lost nic"))
        self.assertEqual(chat.last_service("telegram:1"), "nic_lost")
        self.assertEqual(chat.last_service("telegram:2"), "")


class CallFormTests(unittest.TestCase):
    def run_handler(self, ctx, arguments):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch
        from app.services import tools
        params = SimpleNamespace(arguments=arguments, result_callback=AsyncMock())

        async def go():
            with patch("app.services.forms.send_forms", AsyncMock(return_value={"sent": True})):
                await tools._send_form_handler(params, ctx)
                await asyncio.sleep(0)
        asyncio.run(go())
        return params.result_callback.await_args.args[0]

    def test_wrong_record_id_uses_the_service_from_the_call(self):
        from unittest.mock import AsyncMock
        from app.services.tools import CallContext
        ctx = CallContext(send=AsyncMock(), send_file=AsyncMock())
        ctx.remember("service", "nic_lost", {})
        result = self.run_handler(ctx, {"record_id": "lost_identity_card"})
        self.assertIn("sending", result)

    def test_nothing_found_yet_says_to_ask_not_refuse(self):
        from unittest.mock import AsyncMock
        from app.services import forms
        from app.services.tools import CallContext
        result = self.run_handler(CallContext(send=AsyncMock(), send_file=AsyncMock()), {})
        self.assertEqual(result["reason"], forms.NOT_FOUND_REASON)


class EvalCheckTests(unittest.TestCase):
    def test_fee_found_next_to_sinhala_letters(self):
        self.assertTrue(run_eval.facts_ok(["2,800"], "රු. 2,800ක් (එදිනම සේවාව)"))
        self.assertTrue(run_eval.facts_ok(["1,000"], "Rs. 1000 for a new card"))
        self.assertFalse(run_eval.facts_ok(["1,000"], "Rs. 10,000"))

    def test_script(self):
        self.assertTrue(run_eval.script_ok("si", "ඔබේ හැඳුනුම්පත නැති වුණා නම් NIC"))
        self.assertFalse(run_eval.script_ok("si", "Your NIC was lost"))
        self.assertTrue(run_eval.script_ok("singlish", "mage NIC eka nathi una"))


ANSWER = ("*Replace a lost NIC*\nFor a citizen whose card was lost.\n\n"
          "📄 *Form*\n• Application form: https://drp.gov.lk/forms/3.6.1(a)Form.pdf\n\n"
          "🗺️ https://maps.google.com/?q=Galle\n\n"
          "Source: Department for Registration of Persons — https://drp.gov.lk/en/nic.php\n"
          "✅ Approved by Sahaya officer")


class LayoutTests(unittest.TestCase):
    def test_long_links_become_short_named_links(self):
        text = chat.linked(ANSWER)
        self.assertIn("• [Application form](https://drp.gov.lk/forms/3.6.1%28a%29Form.pdf)", text)
        self.assertIn("Source: [Department for Registration of Persons](https://drp.gov.lk/en/nic.php)", text)
        self.assertIn("🗺️ https://maps.google.com/?q=Galle", text)  # a bare link stays as it is
        self.assertIn("✅ Approved by Sahaya officer", text)

    def test_translated_source_word_is_kept(self):
        self.assertEqual(chat.linked("මූලාශ්‍රය: DRP — https://drp.gov.lk"), "මූලාශ්‍රය: [DRP](https://drp.gov.lk)")
        self.assertEqual(chat.linked("📄 Form: https://a.lk/f.pdf"), "📄 [Form](https://a.lk/f.pdf)")

    def test_text_without_links_is_unchanged(self):
        text = "Is it lost or damaged?\n1. Lost\n2. Damaged: the card is torn"
        self.assertEqual(chat.linked(text), text)

    def test_whatsapp_format_tidies_spacing(self):
        self.assertEqual(chat._whatsapp_format("**Steps**  \n\n\n\n* Go\n- Pay "), "*Steps*\n\n• Go\n• Pay")
        self.assertEqual(chat._whatsapp_format("• Form: https://a.lk/f.pdf\nSource: DRP — https://drp.gov.lk\n✅ Ok"),
                         "• Form: https://a.lk/f.pdf\n\nSource: DRP — https://drp.gov.lk\n✅ Ok")
        self.assertEqual(chat._whatsapp_format("Hi\n\nSource: DRP — https://drp.gov.lk"),
                         "Hi\n\nSource: DRP — https://drp.gov.lk")

    def test_long_bullet_is_split_into_sentences(self):
        where = ("• Through your certifying officer (school Principal, or Grama Niladhari with the Divisional "
                 "Secretary's counter-signature). One Day Service: Head Office, Battaramulla (Terminal D, 9th floor, "
                 "7.30 am to 12.30 pm) or the Galle office. Bring the original documents, e.g. your old card.")
        self.assertEqual(chat._whatsapp_format(where).splitlines(), [
            "• Through your certifying officer (school Principal, or Grama Niladhari with the Divisional "
            "Secretary's counter-signature).",
            "• One Day Service: Head Office, Battaramulla (Terminal D, 9th floor, 7.30 am to 12.30 pm) or the Galle "
            "office.",
            "• Bring the original documents, e.g. your old card."])
        fees = "• Fee: Rs. 1,000 for a new card. Rs. 500 for a copy. " + "x" * 200  # Rs. is not a sentence end
        self.assertEqual(chat._whatsapp_format(fees).splitlines()[:2], ["• Fee: Rs. 1,000 for a new card.",
                                                                        "• Rs. 500 for a copy. " + "x" * 200])
        short = "• Short one. Two sentences."
        self.assertEqual(chat._whatsapp_format(short), short)
        step = "3. Choose the company type and suffix. " + "Type the name and fix what the system shows. " * 5
        lines = chat._whatsapp_format(step).splitlines()
        self.assertEqual(lines[:2], ["3. Choose the company type and suffix.",
                                     "    Type the name and fix what the system shows."])
        self.assertEqual(len(lines), 6)

    def test_telegram_gets_markdown_bold_and_links(self):
        from app.channels.telegram import _telegram_format
        text = _telegram_format("📝 *Steps*\n• Form: https://a.lk/f.pdf")
        self.assertEqual(text, "📝 **Steps**\n• [Form](https://a.lk/f.pdf)")

    def test_eval_layout_check(self):
        self.assertTrue(run_eval.layout_ok(ANSWER))
        self.assertFalse(run_eval.layout_ok("Bring your birth certificate. " * 20))


if __name__ == "__main__":
    unittest.main()
