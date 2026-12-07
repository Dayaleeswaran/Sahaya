import os
import signal
import unittest
from unittest.mock import Mock, call, patch

from app import __main__ as launcher


class ServiceLauncherTests(unittest.TestCase):
    def test_no_processes_start_when_all_services_are_disabled(self):
        with patch.dict(os.environ, {"API_ENABLED": "false"}, clear=True), patch.object(launcher, "_start") as start:
            self.assertEqual(launcher.main(), 0)
        start.assert_not_called()

    def test_starts_only_enabled_services_and_stops_the_remaining_child(self):
        failed_api = Mock()
        failed_api.poll.return_value = 1
        active_telegram = Mock()
        active_telegram.poll.return_value = None
        with (
            patch.dict(os.environ, {"TELEGRAM_ENABLED": "true"}, clear=True),
            patch.object(launcher, "_start", side_effect=[failed_api, active_telegram]) as start,
            patch.object(launcher, "time") as clock,
        ):
            # The API has exited, but the launcher is still supervising Telegram.
            clock.sleep.side_effect = lambda _: signal.raise_signal(signal.SIGINT)
            clock.monotonic.return_value = 0
            self.assertEqual(launcher.main(), 1)

        self.assertEqual(start.call_args_list, [
            call("app.main:app", 7861),
            call("app.entrypoints.telegram:app", 7862),
        ])
        failed_api.wait.assert_not_called()
        active_telegram.wait.assert_called_once_with(timeout=25)
        if os.name == "nt":
            active_telegram.send_signal.assert_called_once_with(signal.CTRL_BREAK_EVENT)
        else:
            active_telegram.terminate.assert_called_once_with()
