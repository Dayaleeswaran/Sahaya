import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from app.channels import telegram
from app.channels.telegram import VOICE_FAILED_REPLY, Telegram


@asynccontextmanager
async def _action(*_):
    yield


def _adapter() -> Telegram:
    adapter = Telegram.__new__(Telegram)
    adapter._last_answer = {}
    adapter._last_callback = {}
    adapter._pending_callbacks = set()
    adapter.active = {}
    adapter._closing = False
    adapter.tasks = Mock()
    adapter.client = SimpleNamespace(action=_action, send_file=AsyncMock(), send_message=AsyncMock())
    return adapter


class VoiceMessageToolTests(unittest.IsolatedAsyncioTestCase):
    async def test_sends_the_given_text_in_the_background(self):
        adapter, sent = _adapter(), []
        tool = adapter._voice_tool(42, "telegram:7", sent)
        with patch.object(adapter, "_voice_in_background", new=Mock(return_value="job")) as job:
            result = await tool("Bring your old card and Rs. 500.")
        self.assertEqual(result["status"], "sending")
        self.assertEqual(sent, ["Bring your old card and Rs. 500."])
        job.assert_called_once_with(42, "Bring your old card and Rs. 500.", "en")
        adapter.tasks.start.assert_called_once()

    async def test_empty_text_reads_the_last_answer_or_says_nothing_to_send(self):
        adapter, sent = _adapter(), []
        tool = adapter._voice_tool(42, "telegram:7", sent)
        self.assertEqual((await tool(""))["status"], "nothing_to_send")
        self.assertEqual(sent, [])
        adapter._last_answer["telegram:7"] = "*Fees*\n• Rs. 500"
        with patch.object(adapter, "_voice_in_background", new=Mock(return_value="job")) as job:
            self.assertEqual((await tool(""))["status"], "sending")
        job.assert_called_once_with(42, "*Fees*\n• Rs. 500", "en")

    async def test_voice_note_is_sent_or_failure_is_reported(self):
        adapter = _adapter()
        with patch.object(telegram.replies, "speak", new=AsyncMock(return_value=(b"ogg", 3))):
            await adapter._voice_in_background(42, "Hello", "en")
        adapter.client.send_file.assert_awaited_once()
        self.assertTrue(adapter.client.send_file.await_args.kwargs["voice_note"])
        adapter.client.send_message.assert_not_awaited()
        with patch.object(telegram.replies, "speak", new=AsyncMock(return_value=None)):
            await adapter._voice_in_background(42, "Hello", "en")
        adapter.client.send_message.assert_awaited_once_with(42, VOICE_FAILED_REPLY)

    async def test_tanglish_and_singlish_users_hear_tamil_and_sinhala(self):
        self.assertEqual(telegram.chat.spoken_language("Voice note la sollu melathiga vibarangala"), "ta")
        self.assertEqual(telegram.chat.spoken_language("melathiga vibarangala anuppu"), "ta")
        self.assertEqual(telegram.chat.spoken_language("voice message ekak widiyata evanna"), "si")
        self.assertEqual(telegram.chat.spoken_language("இதை அனுப்புங்கள்"), "ta")
        self.assertEqual(telegram.chat.spoken_language("send me a voice note"), "en")

        adapter = _adapter()
        speak = AsyncMock(return_value=(b"ogg", 3))
        translate = AsyncMock(return_value="கட்டணம் ரூ. 120")
        with patch.object(telegram.replies, "speak", new=speak), \
                patch.object(telegram.chat, "translate", new=translate):
            await adapter._voice_in_background(42, "Kattanam Rs. 120", "ta")  # romanised -> translated first
            translate.assert_awaited_once_with("Kattanam Rs. 120", "ta")
            speak.assert_awaited_with("கட்டணம் ரூ. 120")
            await adapter._voice_in_background(42, "கட்டணம் ரூ. 120", "ta")  # already Tamil script
            self.assertEqual(translate.await_count, 1)
            translate.return_value = None  # translation failed -> speak the text as it is
            await adapter._voice_in_background(42, "Kattanam Rs. 120", "ta")
            speak.assert_awaited_with("Kattanam Rs. 120")

    async def test_answer_offers_the_tool_and_remembers_the_answer(self):
        adapter = _adapter()
        event = SimpleNamespace(chat_id=42, sender_id=7, reply=AsyncMock())
        with patch.object(telegram.chat, "reply", new=AsyncMock(return_value="*NIC*\n• Rs. 500")) as reply, \
                patch.object(adapter, "_send_voice_note", new=AsyncMock()) as note:
            await adapter._answer(event, "how do I fix my NIC?")
            names = [t.__name__ for t in reply.await_args.kwargs["extra_tools"]]
            self.assertIn("send_voice_message", names)
            self.assertEqual(adapter._last_answer["telegram:7"], "*NIC*\n• Rs. 500")
            note.assert_not_awaited()
            await adapter._answer(event, "hello", voice=True)  # a voice note question gets a voice note answer
            note.assert_awaited_once_with(42, "*NIC*\n• Rs. 500")

    async def test_no_second_voice_note_when_the_tool_already_sent_one(self):
        adapter = _adapter()
        event = SimpleNamespace(chat_id=42, sender_id=7, reply=AsyncMock())

        async def model_calls_tool(user_key, text, extra_tools):
            tool = next(t for t in extra_tools if t.__name__ == "send_voice_message")
            await tool("Short summary.")
            return "The voice message is on its way."

        adapter._last_answer["telegram:7"] = "*NIC* details"
        with patch.object(telegram.chat, "reply", new=model_calls_tool), \
                patch.object(adapter, "_voice_in_background", new=Mock(return_value="job")), \
                patch.object(adapter, "_send_voice_note", new=AsyncMock()) as note, \
                patch.object(telegram.chat, "note_voice_message") as remember:
            await adapter._answer(event, "send it as a voice message", voice=True)
        note.assert_not_awaited()
        self.assertEqual(adapter._last_answer["telegram:7"], "*NIC* details")  # still the details, not "on its way"
        remember.assert_called_once_with("telegram:7", "Short summary.")

    async def test_next_message_is_told_what_the_voice_message_said_once(self):
        chat = telegram.chat
        user = "telegram:voice-note-test"
        chat.note_voice_message(user, "Bring your old card.")
        seen = []

        async def generate(model, contents, config):
            seen.append(contents[-1].parts[0].text)
            return SimpleNamespace(text="Okay.")
        client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
        with patch.object(chat, "_get_client", return_value=client), \
                patch.object(chat, "_needs_style_pass", return_value=False):
            await chat.reply(user, "more details please")
            await chat.reply(user, "thanks, and the fee?")
        self.assertIn("Bring your old card.", seen[0])
        self.assertNotIn("voice message", seen[1])
        self.assertNotIn("voice message", " ".join(p.text for c in chat._history[user] for p in c.parts))
        chat._history.pop(user, None)


if __name__ == "__main__":
    unittest.main()
