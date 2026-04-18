"""Active window title and PID resolution."""

from __future__ import annotations

import logging
import subprocess
import sys

log = logging.getLogger(__name__)

_warned_missing = False


def _linux_active_window() -> tuple[str, int | None]:
    global _warned_missing
    try:
        wid = subprocess.run(
            ["xdotool", "getactivewindow"],
            capture_output=True, text=True, timeout=2,
        )
        if wid.returncode != 0:
            return ("unknown", None)

        window_id = wid.stdout.strip()

        name_result = subprocess.run(
            ["xdotool", "getwindowname", window_id],
            capture_output=True, text=True, timeout=2,
        )
        title = name_result.stdout.strip() if name_result.returncode == 0 else "unknown"

        pid_result = subprocess.run(
            ["xdotool", "getwindowpid", window_id],
            capture_output=True, text=True, timeout=2,
        )
        pid = int(pid_result.stdout.strip()) if pid_result.returncode == 0 else None

        return (title, pid)
    except FileNotFoundError:
        if not _warned_missing:
            log.warning("xdotool not installed — window context unavailable")
            _warned_missing = True
        return ("unknown", None)
    except Exception:
        return ("unknown", None)


def _win32_active_window() -> tuple[str, int | None]:
    try:
        import ctypes
        import ctypes.wintypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ("unknown", None)

        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value or "unknown"

        pid = ctypes.wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

        return (title, pid.value if pid.value else None)
    except Exception:
        return ("unknown", None)


def get_active_window() -> tuple[str, int | None]:
    if sys.platform == "linux":
        return _linux_active_window()
    elif sys.platform == "win32":
        return _win32_active_window()
    return ("unknown", None)
