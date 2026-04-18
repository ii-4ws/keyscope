"""Tests for pynput fallback backend."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from keyscope.capture.pynput_backend import PynputBackend
from keyscope.models import KeyEvent


class TestPynputBackend:
    def test_name(self) -> None:
        b = PynputBackend()
        assert b.name == "pynput"

    def test_platform_supported_always_true(self) -> None:
        b = PynputBackend()
        assert b.platform_supported is True

    @patch("keyscope.capture.pynput_backend.keyboard.Listener")
    def test_start_creates_listener(self, mock_listener_cls: MagicMock) -> None:
        mock_listener = MagicMock()
        mock_listener_cls.return_value = mock_listener

        b = PynputBackend()
        b.start(lambda ev: None)

        mock_listener_cls.assert_called_once()
        mock_listener.start.assert_called_once()

    @patch("keyscope.capture.pynput_backend.keyboard.Listener")
    def test_stop_stops_listener(self, mock_listener_cls: MagicMock) -> None:
        mock_listener = MagicMock()
        mock_listener_cls.return_value = mock_listener

        b = PynputBackend()
        b.start(lambda ev: None)
        b.stop()

        mock_listener.stop.assert_called_once()
        assert b._listener is None

    def test_stop_without_start(self) -> None:
        b = PynputBackend()
        b.stop()  # should not raise


class TestBackendFactory:
    def test_get_pynput(self) -> None:
        from keyscope.capture import get_backend

        b = get_backend("pynput")
        assert b.name == "pynput"

    def test_get_evdev(self) -> None:
        from keyscope.capture import get_backend

        b = get_backend("evdev")
        assert b.name == "evdev"

    def test_get_unknown_raises(self) -> None:
        from keyscope.capture import get_backend

        try:
            get_backend("nonexistent")
            assert False, "should have raised"
        except ValueError:
            pass

    def test_auto_returns_backend(self) -> None:
        from keyscope.capture import get_backend

        b = get_backend("auto")
        assert b.name in ("evdev", "win32", "pynput")
