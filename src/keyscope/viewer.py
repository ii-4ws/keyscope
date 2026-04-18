"""Log viewer — decrypt, filter, stats, export."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from keyscope.models import ClipboardEvent, Event, KeyEvent
from keyscope.storage.reader import LogReader


@dataclass
class ViewStats:
    total_keystrokes: int
    total_clipboard_events: int
    session_duration_seconds: float
    keys_per_minute: float
    top_windows: list[tuple[str, int]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_keystrokes": self.total_keystrokes,
            "total_clipboard_events": self.total_clipboard_events,
            "session_duration_seconds": round(self.session_duration_seconds, 1),
            "keys_per_minute": round(self.keys_per_minute, 1),
            "top_windows": [{"window": w, "count": c} for w, c in self.top_windows],
        }


def load_events(
    paths: list[Path],
    passphrase: str,
) -> list[Event]:
    events: list[Event] = []
    for p in sorted(paths):
        reader = LogReader(p, passphrase)
        events.extend(reader.events())
    return events


def filter_events(
    events: list[Event],
    window_filter: str | None = None,
    after: datetime | None = None,
    before: datetime | None = None,
    key_filter: str | None = None,
) -> list[Event]:
    result: list[Event] = []
    for ev in events:
        ts = datetime.fromisoformat(ev.timestamp)

        if after and ts < after:
            continue
        if before and ts > before:
            continue

        if window_filter or key_filter:
            if isinstance(ev, KeyEvent):
                if window_filter and window_filter.lower() not in ev.window_title.lower():
                    continue
                if key_filter and key_filter.lower() not in ev.key.lower():
                    continue
            elif isinstance(ev, ClipboardEvent):
                if window_filter:
                    continue

        result.append(ev)
    return result


def compute_stats(events: list[Event]) -> ViewStats:
    key_events = [e for e in events if isinstance(e, KeyEvent)]
    clip_events = [e for e in events if isinstance(e, ClipboardEvent)]

    window_counts: Counter[str] = Counter()
    timestamps: list[datetime] = []

    for ev in key_events:
        if ev.window_title:
            window_counts[ev.window_title] += 1
        timestamps.append(datetime.fromisoformat(ev.timestamp))

    duration = 0.0
    if len(timestamps) >= 2:
        timestamps.sort()
        duration = (timestamps[-1] - timestamps[0]).total_seconds()

    kpm = (len(key_events) / (duration / 60.0)) if duration > 0 else 0.0

    return ViewStats(
        total_keystrokes=len(key_events),
        total_clipboard_events=len(clip_events),
        session_duration_seconds=duration,
        keys_per_minute=kpm,
        top_windows=window_counts.most_common(5),
    )


def export_json(events: list[Event], output_path: Path) -> None:
    data = [ev.to_dict() for ev in events]
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
