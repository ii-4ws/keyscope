"""Cross-platform fallback capture using pynput."""

from __future__ import annotations

from collections.abc import Callable

from pynput import keyboard  # type: ignore[import-untyped]

from keyscope.capture.base import CaptureBackend
from keyscope.models import KeyEvent

_MODIFIER_KEYS = {
    keyboard.Key.shift, keyboard.Key.shift_l, keyboard.Key.shift_r,
    keyboard.Key.ctrl, keyboard.Key.ctrl_l, keyboard.Key.ctrl_r,
    keyboard.Key.alt, keyboard.Key.alt_l, keyboard.Key.alt_r,
    keyboard.Key.cmd, keyboard.Key.cmd_l, keyboard.Key.cmd_r,
}

_MODIFIER_NAMES = {
    keyboard.Key.shift: "shift", keyboard.Key.shift_l: "shift",
    keyboard.Key.shift_r: "shift",
    keyboard.Key.ctrl: "ctrl", keyboard.Key.ctrl_l: "ctrl",
    keyboard.Key.ctrl_r: "ctrl",
    keyboard.Key.alt: "alt", keyboard.Key.alt_l: "alt",
    keyboard.Key.alt_r: "alt",
    keyboard.Key.cmd: "meta", keyboard.Key.cmd_l: "meta",
    keyboard.Key.cmd_r: "meta",
}


class PynputBackend(CaptureBackend):
    @property
    def name(self) -> str:
        return "pynput"

    @property
    def platform_supported(self) -> bool:
        return True

    def __init__(self) -> None:
        self._listener: keyboard.Listener | None = None
        self._modifiers_held: set[str] = set()

    def start(self, callback: Callable[[KeyEvent], None]) -> None:
        def _on_press(key: keyboard.Key | keyboard.KeyCode | None) -> None:
            if key is None:
                return

            if key in _MODIFIER_KEYS:
                self._modifiers_held.add(_MODIFIER_NAMES[key])
                return

            if isinstance(key, keyboard.KeyCode) and key.char:
                key_name = key.char
            elif isinstance(key, keyboard.Key):
                key_name = key.name
            else:
                key_name = str(key)

            callback(
                KeyEvent.now(
                    key=key_name,
                    modifiers=sorted(self._modifiers_held),
                )
            )

        def _on_release(key: keyboard.Key | keyboard.KeyCode | None) -> None:
            if key in _MODIFIER_KEYS:
                self._modifiers_held.discard(_MODIFIER_NAMES.get(key, ""))

        self._listener = keyboard.Listener(
            on_press=_on_press,
            on_release=_on_release,
        )
        self._listener.start()

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
            self._listener = None
        self._modifiers_held.clear()
