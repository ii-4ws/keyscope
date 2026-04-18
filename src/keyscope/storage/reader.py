"""Log file reader — decrypts and deserializes events."""

from __future__ import annotations

import base64
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from keyscope.crypto import decrypt, derive_key
from keyscope.models import ClipboardEvent, Event, KeyEvent, SessionInfo

MAGIC = "KSCOPE01"


class LogReader:
    def __init__(self, path: str | Path, passphrase: str) -> None:
        self._path = Path(path)
        self._passphrase = passphrase
        self._salt: bytes = b""
        self._key: bytes = b""
        self._session: SessionInfo | None = None

    def _parse_header(self, line: bytes) -> None:
        header: dict[str, Any] = json.loads(line)
        if header.get("magic") != MAGIC:
            raise ValueError(f"invalid log file: bad magic in {self._path}")
        self._salt = base64.b64decode(header["salt"])
        self._key = derive_key(self._passphrase, self._salt)

        if "session" in header:
            session_blob = base64.b64decode(header["session"])
            session_json = decrypt(session_blob, self._key)
            self._session = SessionInfo.from_dict(json.loads(session_json))

    @property
    def session(self) -> SessionInfo | None:
        return self._session

    def events(self) -> Iterator[Event]:
        with open(self._path, "rb") as fh:
            header_line = fh.readline()
            self._parse_header(header_line)

            for line in fh:
                line = line.strip()
                if not line:
                    continue
                blob = base64.b64decode(line)
                plaintext = decrypt(blob, self._key)
                d: dict[str, Any] = json.loads(plaintext)

                event_type = d.get("type")
                if event_type == "key":
                    yield KeyEvent.from_dict(d)
                elif event_type == "clipboard":
                    yield ClipboardEvent.from_dict(d)
