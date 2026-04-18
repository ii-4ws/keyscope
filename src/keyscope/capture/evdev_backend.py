"""Linux keystroke capture via evdev — reads directly from /dev/input."""

from __future__ import annotations

import sys
import threading
from collections.abc import Callable

from keyscope.capture.base import CaptureBackend
from keyscope.models import KeyEvent

_MODIFIER_CODES: dict[int, str] = {}
_KEY_NAMES: dict[int, str] = {}


def _init_mappings() -> None:
    if _MODIFIER_CODES:
        return
    from evdev import ecodes  # type: ignore[import-untyped]

    modifier_map = {
        ecodes.KEY_LEFTSHIFT: "shift",
        ecodes.KEY_RIGHTSHIFT: "shift",
        ecodes.KEY_LEFTCTRL: "ctrl",
        ecodes.KEY_RIGHTCTRL: "ctrl",
        ecodes.KEY_LEFTALT: "alt",
        ecodes.KEY_RIGHTALT: "alt",
        ecodes.KEY_LEFTMETA: "meta",
        ecodes.KEY_RIGHTMETA: "meta",
        ecodes.KEY_CAPSLOCK: "capslock",
    }
    _MODIFIER_CODES.update(modifier_map)

    for code, names in ecodes.KEY.items():
        label = names[0] if isinstance(names, (list, tuple)) else names
        label = str(label).replace("KEY_", "").lower()
        _KEY_NAMES[code] = label


def _find_keyboards() -> list[str]:
    from evdev import InputDevice, ecodes, list_devices  # type: ignore[import-untyped]

    paths: list[str] = []
    for path in list_devices():
        dev = InputDevice(path)
        caps = dev.capabilities(verbose=False)
        if ecodes.EV_KEY in caps:
            paths.append(path)
    return paths


class EvdevBackend(CaptureBackend):
    @property
    def name(self) -> str:
        return "evdev"

    @property
    def platform_supported(self) -> bool:
        return sys.platform == "linux"

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._threads: list[threading.Thread] = []
        self._modifiers_held: set[str] = set()

    def start(self, callback: Callable[[KeyEvent], None]) -> None:
        from evdev import InputDevice, ecodes  # type: ignore[import-untyped]

        _init_mappings()
        paths = _find_keyboards()
        if not paths:
            raise RuntimeError("no keyboard devices found — are you root?")

        self._stop_event.clear()
        for path in paths:
            dev = InputDevice(path)
            t = threading.Thread(
                target=self._read_loop,
                args=(dev, ecodes.EV_KEY, callback),
                daemon=True,
            )
            t.start()
            self._threads.append(t)

    def _read_loop(
        self,
        dev: object,
        ev_key: int,
        callback: Callable[[KeyEvent], None],
    ) -> None:
        from evdev import InputDevice, categorize  # type: ignore[import-untyped]
        from evdev import KeyEvent as EvKeyEvent

        assert isinstance(dev, InputDevice)
        for event in dev.read_loop():
            if self._stop_event.is_set():
                break
            if event.type != ev_key:
                continue
            key_event = categorize(event)
            code = key_event.scancode  # type: ignore[union-attr]

            if code in _MODIFIER_CODES:
                mod = _MODIFIER_CODES[code]
                if key_event.keystate == EvKeyEvent.key_down:  # type: ignore[union-attr]
                    self._modifiers_held.add(mod)
                elif key_event.keystate == EvKeyEvent.key_up:  # type: ignore[union-attr]
                    self._modifiers_held.discard(mod)
                continue

            if key_event.keystate != EvKeyEvent.key_down:  # type: ignore[union-attr]
                continue

            key_name = _KEY_NAMES.get(code, f"unknown_{code}")
            callback(
                KeyEvent.now(
                    key=key_name,
                    modifiers=sorted(self._modifiers_held),
                )
            )

    def stop(self) -> None:
        self._stop_event.set()
        for t in self._threads:
            t.join(timeout=2.0)
        self._threads.clear()
        self._modifiers_held.clear()
