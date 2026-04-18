"""Tests for evdev backend with mocked devices."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from keyscope.capture.evdev_backend import EvdevBackend


class TestEvdevBackend:
    def test_name(self) -> None:
        b = EvdevBackend()
        assert b.name == "evdev"

    def test_platform_supported(self) -> None:
        b = EvdevBackend()
        import sys
        assert b.platform_supported == (sys.platform == "linux")

    @patch("keyscope.capture.evdev_backend._find_keyboards")
    @patch("keyscope.capture.evdev_backend._init_mappings")
    def test_start_no_keyboards_raises(
        self, mock_init: MagicMock, mock_find: MagicMock
    ) -> None:
        mock_find.return_value = []
        b = EvdevBackend()
        try:
            b.start(lambda ev: None)
            assert False, "should have raised"
        except RuntimeError as e:
            assert "no keyboard" in str(e)

    def test_stop_clears_state(self) -> None:
        b = EvdevBackend()
        b._modifiers_held.add("shift")
        b.stop()
        assert len(b._modifiers_held) == 0
        assert len(b._threads) == 0


class TestVkMapping:
    def test_key_names_populated(self) -> None:
        from keyscope.capture.evdev_backend import _init_mappings, _KEY_NAMES

        _init_mappings()
        assert len(_KEY_NAMES) > 0

    def test_modifier_codes_populated(self) -> None:
        from keyscope.capture.evdev_backend import _init_mappings, _MODIFIER_CODES

        _init_mappings()
        assert len(_MODIFIER_CODES) > 0
