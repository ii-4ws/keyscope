"""Capture backend registry and auto-detection."""

from __future__ import annotations

import sys

from keyscope.capture.base import CaptureBackend


def get_backend(name: str | None = None) -> CaptureBackend:
    if name is None or name == "auto":
        if sys.platform == "linux":
            name = "evdev"
        elif sys.platform == "win32":
            name = "win32"
        else:
            name = "pynput"

    if name == "evdev":
        from keyscope.capture.evdev_backend import EvdevBackend

        return EvdevBackend()
    elif name == "win32":
        from keyscope.capture.win32_backend import Win32Backend

        return Win32Backend()
    elif name == "pynput":
        from keyscope.capture.pynput_backend import PynputBackend

        return PynputBackend()
    else:
        raise ValueError(f"unknown backend: {name!r}")


__all__ = ["CaptureBackend", "get_backend"]
