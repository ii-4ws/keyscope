"""Data models for keyscope events and sessions."""

from __future__ import annotations

import platform
import socket
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import keyscope


@dataclass(frozen=True)
class KeyEvent:
    timestamp: str
    key: str
    modifiers: list[str] = field(default_factory=list)
    window_title: str = ""
    window_pid: int | None = None

    @staticmethod
    def now(
        key: str,
        modifiers: list[str] | None = None,
        window_title: str = "",
        window_pid: int | None = None,
    ) -> KeyEvent:
        return KeyEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            key=key,
            modifiers=modifiers or [],
            window_title=window_title,
            window_pid=window_pid,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "key",
            "timestamp": self.timestamp,
            "key": self.key,
            "modifiers": self.modifiers,
            "window_title": self.window_title,
            "window_pid": self.window_pid,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> KeyEvent:
        return cls(
            timestamp=d["timestamp"],
            key=d["key"],
            modifiers=d.get("modifiers", []),
            window_title=d.get("window_title", ""),
            window_pid=d.get("window_pid"),
        )


@dataclass(frozen=True)
class ClipboardEvent:
    timestamp: str
    content_hash: str
    content_preview: str = ""

    @staticmethod
    def now(content_hash: str, content_preview: str = "") -> ClipboardEvent:
        return ClipboardEvent(
            timestamp=datetime.now(timezone.utc).isoformat(),
            content_hash=content_hash,
            content_preview=content_preview,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "clipboard",
            "timestamp": self.timestamp,
            "content_hash": self.content_hash,
            "content_preview": self.content_preview,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ClipboardEvent:
        return cls(
            timestamp=d["timestamp"],
            content_hash=d["content_hash"],
            content_preview=d.get("content_preview", ""),
        )


@dataclass(frozen=True)
class SessionInfo:
    start_time: str
    hostname: str
    platform: str
    backend_name: str
    version: str

    @staticmethod
    def create(backend_name: str) -> SessionInfo:
        return SessionInfo(
            start_time=datetime.now(timezone.utc).isoformat(),
            hostname=socket.gethostname(),
            platform=platform.system(),
            backend_name=backend_name,
            version=keyscope.__version__,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "session",
            "start_time": self.start_time,
            "hostname": self.hostname,
            "platform": self.platform,
            "backend_name": self.backend_name,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> SessionInfo:
        return cls(
            start_time=d["start_time"],
            hostname=d["hostname"],
            platform=d["platform"],
            backend_name=d["backend_name"],
            version=d["version"],
        )


Event = KeyEvent | ClipboardEvent
