"""Tests for the monitor orchestrator with mocked backends."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from keyscope.config import Config
from keyscope.models import KeyEvent
from keyscope.monitor import Monitor
from keyscope.storage.reader import LogReader


class TestMonitor:
    @patch("keyscope.monitor.get_backend")
    @patch("keyscope.monitor.get_active_window")
    def test_key_events_written_to_storage(
        self, mock_window: MagicMock, mock_get_backend: MagicMock, tmp_path: Path
    ) -> None:
        mock_window.return_value = ("TestApp", 42)

        mock_backend = MagicMock()
        mock_backend.name = "mock"
        captured_callback = None

        def _capture_start(cb: object) -> None:
            nonlocal captured_callback
            captured_callback = cb

        mock_backend.start.side_effect = _capture_start
        mock_get_backend.return_value = mock_backend

        config = Config(output_dir=str(tmp_path), clipboard_enabled=False)
        monitor = Monitor(config, passphrase="test")
        monitor.start()

        assert captured_callback is not None
        captured_callback(KeyEvent.now("a"))
        captured_callback(KeyEvent.now("b", modifiers=["ctrl"]))

        monitor.stop()

        files = list(tmp_path.glob("*.enc"))
        assert len(files) == 1

        reader = LogReader(files[0], passphrase="test")
        events = list(reader.events())
        assert len(events) == 2
        assert events[0].key == "a"
        assert events[0].window_title == "TestApp"
        assert events[0].window_pid == 42
        assert events[1].modifiers == ["ctrl"]

    @patch("keyscope.monitor.get_backend")
    def test_stop_without_start(self, mock_get_backend: MagicMock) -> None:
        mock_backend = MagicMock()
        mock_backend.name = "mock"
        mock_get_backend.return_value = mock_backend

        config = Config()
        monitor = Monitor(config, passphrase="x")
        monitor.stop()  # should not raise

    @patch("keyscope.monitor.get_backend")
    def test_backend_name(self, mock_get_backend: MagicMock) -> None:
        mock_backend = MagicMock()
        mock_backend.name = "evdev"
        mock_get_backend.return_value = mock_backend

        config = Config()
        monitor = Monitor(config, passphrase="x")
        assert monitor.backend_name == "evdev"
