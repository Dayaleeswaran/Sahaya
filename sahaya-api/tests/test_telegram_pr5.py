import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from app.channels.telegram import MESSAGE_ERROR_REPLY, Telegram
from app.channels.telegram_transport import TelegramCallTransport


class TelegramPR5Tests(unittest.IsolatedAsyncioTestCase):
    async def test_greeting_waits_for_the_call_and_pipeline(self):
        for order in (("call_connected", "pipeline_ready"), ("pipeline_ready", "call_connected")):
            with self.subTest(order=order):
                transport = TelegramCallTransport(Mock(), chat_id=42)
                transport._call_event_handler = AsyncMock()
                await getattr(transport, order[0])()
                transport._call_event_handler.assert_not_awaited()
                await getattr(transport, order[1])()
                transport._call_event_handler.assert_awaited_once_with("on_client_connected", 42)

        transport = TelegramCallTransport(Mock(), chat_id=42)
        transport._call_event_handler = AsyncMock()
        await transport.call_ended()
        await transport.pipeline_ready()
        await transport.call_connected()
        transport._call_event_handler.assert_awaited_once_with("on_client_disconnected", 42)

    async def test_telegram_call_limit_and_duplicate_update(self):
        adapter = Telegram.__new__(Telegram)
        adapter.active = {1: Mock(), 2: Mock(), 3: Mock()}
        adapter.max_calls = 3
        adapter._closing = False
        adapter._pending_callbacks = set()
        adapter.calls = SimpleNamespace(leave_call=AsyncMock())
        adapter._connect = AsyncMock()

        await adapter.on_incoming_call(None, SimpleNamespace(chat_id=1))
        adapter.calls.leave_call.assert_not_awaited()
        await adapter.on_incoming_call(None, SimpleNamespace(chat_id=4))
        adapter.calls.leave_call.assert_awaited_once_with(4)
        adapter._connect.assert_not_awaited()
        self.assertEqual((await adapter._callback_tool(2)())["status"], "already_on_call")
        self.assertEqual((await adapter._callback_tool(4)())["status"], "busy")

        adapter.active.pop(3)
        await adapter.on_incoming_call(None, SimpleNamespace(chat_id=4))
        adapter._connect.assert_awaited_once_with(4)

    async def test_missed_messages_age_limit_and_error_reply(self):
        adapter = Telegram.__new__(Telegram)
        now = datetime.now(UTC)
        old = SimpleNamespace(message=SimpleNamespace(date=now - timedelta(hours=2)), reply=AsyncMock())
        recent = SimpleNamespace(message=SimpleNamespace(date=now - timedelta(minutes=20)), reply=AsyncMock())
        with patch.object(adapter, "_handle_message", new_callable=AsyncMock) as handle:
            await adapter.on_message(old)
            handle.assert_not_awaited()
            handle.side_effect = RuntimeError
            await adapter.on_message(recent)
            handle.assert_awaited_once_with(recent)
            recent.reply.assert_awaited_once_with(MESSAGE_ERROR_REPLY)
