"""Windows keystroke capture via SetWindowsHookExW (low-level keyboard hook).

Uses ctypes to call Win32 API directly — no third-party library needed on
Windows. Only executes on Windows; on other platforms, platform_supported
returns False and start() raises.
"""

from __future__ import annotations

import sys
import threading
from collections.abc import Callable

from keyscope.capture.base import CaptureBackend
from keyscope.models import KeyEvent

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104

VK_MODIFIERS: dict[int, str] = {
    0xA0: "shift",   # VK_LSHIFT
    0xA1: "shift",   # VK_RSHIFT
    0xA2: "ctrl",    # VK_LCONTROL
    0xA3: "ctrl",    # VK_RCONTROL
    0xA4: "alt",     # VK_LMENU
    0xA5: "alt",     # VK_RMENU
    0x5B: "meta",    # VK_LWIN
    0x5C: "meta",    # VK_RWIN
    0x14: "capslock",  # VK_CAPITAL
}

VK_NAMES: dict[int, str] = {
    0x08: "backspace", 0x09: "tab", 0x0D: "enter", 0x1B: "escape",
    0x20: "space", 0x2E: "delete", 0x25: "left", 0x26: "up",
    0x27: "right", 0x28: "down", 0x21: "pageup", 0x22: "pagedown",
    0x23: "end", 0x24: "home", 0x2D: "insert",
    **{0x70 + i: f"f{i + 1}" for i in range(12)},
}


def _vk_to_name(vk: int) -> str:
    if vk in VK_NAMES:
        return VK_NAMES[vk]
    if 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x41 <= vk <= 0x5A:
        return chr(vk).lower()
    if 0x60 <= vk <= 0x69:
        return f"numpad_{vk - 0x60}"
    return f"vk_{vk:#04x}"


class Win32Backend(CaptureBackend):
    @property
    def name(self) -> str:
        return "win32"

    @property
    def platform_supported(self) -> bool:
        return sys.platform == "win32"

    def __init__(self) -> None:
        self._hook_handle: object = None
        self._thread: threading.Thread | None = None
        self._modifiers_held: set[str] = set()

    def start(self, callback: Callable[[KeyEvent], None]) -> None:
        if sys.platform != "win32":
            raise RuntimeError("win32 backend requires Windows")

        import ctypes
        import ctypes.wintypes

        hook_proc_type = ctypes.CFUNCTYPE(
            ctypes.wintypes.LPARAM,
            ctypes.c_int,
            ctypes.wintypes.WPARAM,
            ctypes.wintypes.LPARAM,
        )

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]

        def _hook_proc(
            n_code: int, w_param: int, l_param: int
        ) -> int:
            if n_code >= 0 and w_param in (WM_KEYDOWN, WM_SYSKEYDOWN):
                vk = ctypes.cast(
                    l_param, ctypes.POINTER(ctypes.wintypes.DWORD)
                ).contents.value

                if vk in VK_MODIFIERS:
                    self._modifiers_held.add(VK_MODIFIERS[vk])
                else:
                    key_name = _vk_to_name(vk)
                    callback(
                        KeyEvent.now(
                            key=key_name,
                            modifiers=sorted(self._modifiers_held),
                        )
                    )
            return user32.CallNextHookEx(self._hook_handle, n_code, w_param, l_param)

        self._proc_ref = hook_proc_type(_hook_proc)

        def _run() -> None:
            self._hook_handle = user32.SetWindowsHookExW(
                WH_KEYBOARD_LL, self._proc_ref, None, 0
            )
            msg = ctypes.wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

        self._thread = threading.Thread(target=_run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if sys.platform != "win32":
            return
        import ctypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        if self._hook_handle:
            user32.UnhookWindowsHookEx(self._hook_handle)
            self._hook_handle = None
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None
        self._modifiers_held.clear()
