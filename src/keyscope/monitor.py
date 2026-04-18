"""Monitor orchestrator — wires capture, context, and storage."""

from __future__ import annotations

import logging
import signal
import sys
from datetime import datetime, timezone
from typing import Any

from keyscope.capture import CaptureBackend, get_backend
from keyscope.config import Config
from keyscope.context.clipboard import ClipboardWatcher
from keyscope.context.window import get_active_window
from keyscope.models import ClipboardEvent, KeyEvent, SessionInfo
from keyscope.storage.writer import LogWriter

log = logging.getLogger(__name__)


class Monitor:
    def __init__(
        self,
        config: Config,
        passphrase: str,
        backend_override: str | None = None,
    ) -> None:
        self._config = config
        self._passphrase = passphrase
        self._backend: CaptureBackend = get_backend(backend_override or config.backend)
        self._writer: LogWriter | None = None
        self._clipboard: ClipboardWatcher | None = None
        self._running = False
        self._session: SessionInfo | None = None

    @property
    def backend_name(self) -> str:
        return self._backend.name

    def _on_key(self, event: KeyEvent) -> None:
        title, pid = get_active_window()
        enriched = KeyEvent(
            timestamp=event.timestamp,
            key=event.key,
            modifiers=event.modifiers,
            window_title=title,
            window_pid=pid,
        )
        if self._writer:
            self._writer.write_event(enriched)

    def _on_clipboard(self, event: ClipboardEvent) -> None:
        if self._writer:
            self._writer.write_event(event)

    def start(self) -> None:
        self._session = SessionInfo.create(self._backend.name)
        self._writer = LogWriter(
            output_dir=self._config.output_dir,
            passphrase=self._passphrase,
            rotation_size_bytes=self._config.rotation_size_bytes,
            rotation_age_seconds=self._config.rotation_age_seconds,
        )
        self._writer.start_session(self._session)

        if self._config.clipboard_enabled:
            self._clipboard = ClipboardWatcher(
                callback=self._on_clipboard,
                poll_interval=self._config.clipboard_poll_seconds,
            )
            self._clipboard.start()

        self._running = True
        log.info(
            "monitoring started — backend=%s, output=%s",
            self._backend.name,
            self._config.output_dir,
        )

        self._backend.start(self._on_key)

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        self._backend.stop()
        if self._clipboard:
            self._clipboard.stop()
        total = 0
        if self._writer:
            total = self._writer.total_events
            self._writer.close()
        log.info("monitoring stopped — %d events captured", total)

    def run_until_interrupted(self) -> int:
        """Blocks until SIGINT/SIGTERM. Returns total event count."""
        stop_requested = False

        def _handler(signum: int, frame: Any) -> None:
            nonlocal stop_requested
            if not stop_requested:
                stop_requested = True
                self.stop()

        signal.signal(signal.SIGINT, _handler)
        signal.signal(signal.SIGTERM, _handler)

        self.start()

        try:
            signal.pause()
        except AttributeError:
            import time
            while self._running:
                time.sleep(0.5)

        if self._running:
            self.stop()

        return self._writer.total_events if self._writer else 0
