"""Clipboard change detection via polling."""

from __future__ import annotations

import hashlib
import logging
import subprocess
import sys
import threading
from collections.abc import Callable

from keyscope.models import ClipboardEvent

log = logging.getLogger(__name__)

PREVIEW_MAX = 100


def _get_clipboard_linux() -> str | None:
    try:
        r = subprocess.run(
            ["xclip", "-selection", "clipboard", "-o"],
            capture_output=True, text=True, timeout=2,
        )
        return r.stdout if r.returncode == 0 else None
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def _get_clipboard_win32() -> str | None:
    try:
        import ctypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        cf_unicode = 13

        if not user32.OpenClipboard(None):
            return None
        try:
            handle = user32.GetClipboardData(cf_unicode)
            if not handle:
                return None
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                return None
            try:
                return ctypes.wstring_at(ptr)  # type: ignore[attr-defined]
            finally:
                kernel32.GlobalUnlock(handle)
        finally:
            user32.CloseClipboard()
    except Exception:
        return None


def _get_clipboard() -> str | None:
    if sys.platform == "linux":
        return _get_clipboard_linux()
    elif sys.platform == "win32":
        return _get_clipboard_win32()
    return None


class ClipboardWatcher:
    def __init__(
        self,
        callback: Callable[[ClipboardEvent], None],
        poll_interval: float = 2.0,
    ) -> None:
        self._callback = callback
        self._poll_interval = poll_interval
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_hash: str = ""

    def start(self) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def _poll_loop(self) -> None:
        while not self._stop_event.wait(timeout=self._poll_interval):
            content = _get_clipboard()
            if content is None:
                continue
            h = hashlib.sha256(content.encode("utf-8", errors="replace")).hexdigest()
            if h != self._last_hash:
                self._last_hash = h
                preview = content[:PREVIEW_MAX]
                self._callback(ClipboardEvent.now(content_hash=h, content_preview=preview))

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=3.0)
            self._thread = None
