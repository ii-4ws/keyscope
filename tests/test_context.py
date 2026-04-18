"""Tests for window context and clipboard monitoring."""

from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

from keyscope.context.clipboard import ClipboardWatcher
from keyscope.context.window import get_active_window
from keyscope.models import ClipboardEvent


class TestWindowContext:
    @patch("keyscope.context.window.subprocess.run")
    def test_linux_returns_title_and_pid(self, mock_run: MagicMock) -> None:
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="12345\n"),
            MagicMock(returncode=0, stdout="Firefox\n"),
            MagicMock(returncode=0, stdout="9876\n"),
        ]
        with patch("keyscope.context.window.sys") as mock_sys:
            mock_sys.platform = "linux"
            from keyscope.context.window import _linux_active_window

            title, pid = _linux_active_window()
            assert title == "Firefox"
            assert pid == 9876

    @patch("keyscope.context.window.subprocess.run")
    def test_linux_xdotool_missing(self, mock_run: MagicMock) -> None:
        mock_run.side_effect = FileNotFoundError
        from keyscope.context.window import _linux_active_window

        title, pid = _linux_active_window()
        assert title == "unknown"
        assert pid is None

    @patch("keyscope.context.window.subprocess.run")
    def test_linux_xdotool_fails(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=1, stdout="")
        from keyscope.context.window import _linux_active_window

        title, pid = _linux_active_window()
        assert title == "unknown"
        assert pid is None


class TestClipboardWatcher:
    @patch("keyscope.context.clipboard._get_clipboard")
    def test_detects_change(self, mock_clip: MagicMock) -> None:
        events: list[ClipboardEvent] = []
        call_count = 0
        values = [None, "hello", "hello", "world"]

        def _side_effect() -> str | None:
            nonlocal call_count
            if call_count < len(values):
                val = values[call_count]
                call_count += 1
                return val
            return "world"

        mock_clip.side_effect = _side_effect

        watcher = ClipboardWatcher(callback=events.append, poll_interval=0.05)
        watcher.start()
        time.sleep(0.4)
        watcher.stop()

        assert len(events) >= 1
        assert events[0].content_preview == "hello"

    @patch("keyscope.context.clipboard._get_clipboard")
    def test_no_duplicate_events(self, mock_clip: MagicMock) -> None:
        events: list[ClipboardEvent] = []
        mock_clip.return_value = "same"

        watcher = ClipboardWatcher(callback=events.append, poll_interval=0.05)
        watcher.start()
        time.sleep(0.3)
        watcher.stop()

        assert len(events) == 1

    def test_stop_without_start(self) -> None:
        watcher = ClipboardWatcher(callback=lambda e: None)
        watcher.stop()  # should not raise

    @patch("keyscope.context.clipboard._get_clipboard")
    def test_preview_truncated(self, mock_clip: MagicMock) -> None:
        events: list[ClipboardEvent] = []
        long_text = "A" * 200
        mock_clip.return_value = long_text

        watcher = ClipboardWatcher(callback=events.append, poll_interval=0.05)
        watcher.start()
        time.sleep(0.2)
        watcher.stop()

        assert len(events) == 1
        assert len(events[0].content_preview) == 100
