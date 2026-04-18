"""Encrypted JSON-lines log writer with file rotation."""

from __future__ import annotations

import base64
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from keyscope.crypto import derive_key, encrypt, generate_salt
from keyscope.models import Event, SessionInfo

MAGIC = b"KSCOPE01"
HEADER_VERSION = 1


class LogWriter:
    def __init__(
        self,
        output_dir: str | Path,
        passphrase: str,
        rotation_size_bytes: int = 5 * 1024 * 1024,
        rotation_age_seconds: int = 3600,
    ) -> None:
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._passphrase = passphrase
        self._rotation_size = rotation_size_bytes
        self._rotation_age = rotation_age_seconds
        self._lock = threading.Lock()

        self._salt: bytes = b""
        self._key: bytes = b""
        self._file: Any = None
        self._file_path: Path | None = None
        self._file_start: float = 0.0
        self._file_counter = 0
        self._total_events = 0

    def _rotate(self, session_info: SessionInfo | None = None) -> None:
        if self._file is not None:
            self._file.close()

        self._salt = generate_salt()
        self._key = derive_key(self._passphrase, self._salt)
        self._file_counter += 1

        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        name = f"keyscope_{ts}_{self._file_counter:03d}.enc"
        self._file_path = self._output_dir / name
        self._file = open(self._file_path, "wb")  # noqa: SIM115
        self._file_start = datetime.now(timezone.utc).timestamp()

        header = {
            "magic": MAGIC.decode(),
            "version": HEADER_VERSION,
            "salt": base64.b64encode(self._salt).decode(),
        }
        if session_info:
            session_blob = encrypt(
                json.dumps(session_info.to_dict()).encode(), self._key
            )
            header["session"] = base64.b64encode(session_blob).decode()

        header_line = json.dumps(header).encode() + b"\n"
        self._file.write(header_line)

    def write_event(self, event: Event) -> None:
        with self._lock:
            if self._file is None:
                self._rotate()

            payload = json.dumps(event.to_dict()).encode()
            blob = encrypt(payload, self._key)
            line = base64.b64encode(blob) + b"\n"
            self._file.write(line)
            self._file.flush()
            self._total_events += 1

            if self._needs_rotation():
                self._rotate()

    def _needs_rotation(self) -> bool:
        if self._file is None or self._file_path is None:
            return False
        now = datetime.now(timezone.utc).timestamp()
        if now - self._file_start >= self._rotation_age:
            return True
        try:
            if self._file_path.stat().st_size >= self._rotation_size:
                return True
        except OSError:
            pass
        return False

    def start_session(self, session_info: SessionInfo) -> None:
        with self._lock:
            self._rotate(session_info)

    def close(self) -> None:
        with self._lock:
            if self._file is not None:
                self._file.close()
                self._file = None

    @property
    def total_events(self) -> int:
        return self._total_events
