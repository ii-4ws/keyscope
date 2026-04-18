"""Tests for log viewer — filtering and stats."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from keyscope.models import ClipboardEvent, KeyEvent, SessionInfo
from keyscope.storage.writer import LogWriter
from keyscope.viewer import compute_stats, export_json, filter_events, load_events


def _make_key(key: str, ts: str = "2026-01-15T10:00:00+00:00", window: str = "App") -> KeyEvent:
    return KeyEvent(timestamp=ts, key=key, window_title=window)


def _write_test_log(tmp_path: Path, passphrase: str = "pw") -> Path:
    writer = LogWriter(tmp_path, passphrase=passphrase)
    writer.start_session(SessionInfo.create("test"))
    writer.write_event(_make_key("a", "2026-01-15T10:00:00+00:00", "Firefox"))
    writer.write_event(_make_key("b", "2026-01-15T10:00:01+00:00", "Firefox"))
    writer.write_event(_make_key("c", "2026-01-15T10:00:02+00:00", "Terminal"))
    writer.write_event(ClipboardEvent.now("hash1", "pasted text"))
    writer.write_event(_make_key("d", "2026-01-15T10:00:05+00:00", "Terminal"))
    writer.close()
    return list(tmp_path.glob("*.enc"))[0]


class TestLoadEvents:
    def test_loads_from_file(self, tmp_path: Path) -> None:
        path = _write_test_log(tmp_path)
        events = load_events([path], "pw")
        assert len(events) == 5


class TestFilterEvents:
    def test_filter_by_window(self, tmp_path: Path) -> None:
        path = _write_test_log(tmp_path)
        events = load_events([path], "pw")
        filtered = filter_events(events, window_filter="Firefox")
        assert len(filtered) == 2
        assert all(isinstance(e, KeyEvent) and e.window_title == "Firefox" for e in filtered)

    def test_filter_by_time_after(self, tmp_path: Path) -> None:
        path = _write_test_log(tmp_path)
        events = load_events([path], "pw")
        after = datetime(2026, 1, 15, 10, 0, 1, tzinfo=timezone.utc)
        filtered = filter_events(events, after=after)
        key_events = [e for e in filtered if isinstance(e, KeyEvent)]
        assert all(e.key in ("b", "c", "d") for e in key_events)

    def test_no_filter_returns_all(self, tmp_path: Path) -> None:
        path = _write_test_log(tmp_path)
        events = load_events([path], "pw")
        filtered = filter_events(events)
        assert len(filtered) == len(events)


class TestComputeStats:
    def test_stats(self, tmp_path: Path) -> None:
        path = _write_test_log(tmp_path)
        events = load_events([path], "pw")
        stats = compute_stats(events)
        assert stats.total_keystrokes == 4
        assert stats.total_clipboard_events == 1
        assert stats.session_duration_seconds == 5.0
        assert len(stats.top_windows) == 2

    def test_empty_events(self) -> None:
        stats = compute_stats([])
        assert stats.total_keystrokes == 0
        assert stats.keys_per_minute == 0.0

    def test_to_dict(self, tmp_path: Path) -> None:
        path = _write_test_log(tmp_path)
        events = load_events([path], "pw")
        stats = compute_stats(events)
        d = stats.to_dict()
        assert "total_keystrokes" in d
        assert "top_windows" in d


class TestExportJson:
    def test_export(self, tmp_path: Path) -> None:
        path = _write_test_log(tmp_path)
        events = load_events([path], "pw")
        out = tmp_path / "export.json"
        export_json(events, out)
        assert out.exists()

        import json
        data = json.loads(out.read_text())
        assert len(data) == 5
