"""Tests for encrypted log writer and reader."""

from __future__ import annotations

from pathlib import Path

from keyscope.models import ClipboardEvent, KeyEvent, SessionInfo
from keyscope.storage.reader import LogReader
from keyscope.storage.writer import LogWriter


class TestWriteReadRoundTrip:
    def test_single_event(self, tmp_path: Path) -> None:
        writer = LogWriter(tmp_path, passphrase="test")
        session = SessionInfo.create("pynput")
        writer.start_session(session)

        ev = KeyEvent.now("a", modifiers=["ctrl"], window_title="Terminal")
        writer.write_event(ev)
        writer.close()

        files = list(tmp_path.glob("*.enc"))
        assert len(files) == 1

        reader = LogReader(files[0], passphrase="test")
        events = list(reader.events())
        assert len(events) == 1
        assert isinstance(events[0], KeyEvent)
        assert events[0].key == "a"
        assert events[0].modifiers == ["ctrl"]

    def test_mixed_events(self, tmp_path: Path) -> None:
        writer = LogWriter(tmp_path, passphrase="pw")
        writer.start_session(SessionInfo.create("evdev"))

        writer.write_event(KeyEvent.now("x"))
        writer.write_event(ClipboardEvent.now("abc123", "hello"))
        writer.write_event(KeyEvent.now("y"))
        writer.close()

        reader = LogReader(list(tmp_path.glob("*.enc"))[0], passphrase="pw")
        events = list(reader.events())
        assert len(events) == 3
        assert isinstance(events[0], KeyEvent)
        assert isinstance(events[1], ClipboardEvent)
        assert isinstance(events[2], KeyEvent)

    def test_session_info_recovered(self, tmp_path: Path) -> None:
        session = SessionInfo.create("evdev")
        writer = LogWriter(tmp_path, passphrase="s")
        writer.start_session(session)
        writer.close()

        reader = LogReader(list(tmp_path.glob("*.enc"))[0], passphrase="s")
        list(reader.events())
        assert reader.session is not None
        assert reader.session.backend_name == "evdev"

    def test_wrong_passphrase_fails(self, tmp_path: Path) -> None:
        writer = LogWriter(tmp_path, passphrase="right")
        writer.start_session(SessionInfo.create("pynput"))
        writer.write_event(KeyEvent.now("z"))
        writer.close()

        reader = LogReader(list(tmp_path.glob("*.enc"))[0], passphrase="wrong")
        try:
            list(reader.events())
            assert False, "should have raised"
        except Exception:
            pass

    def test_total_events_counter(self, tmp_path: Path) -> None:
        writer = LogWriter(tmp_path, passphrase="p")
        writer.start_session(SessionInfo.create("pynput"))
        for i in range(10):
            writer.write_event(KeyEvent.now(str(i)))
        writer.close()
        assert writer.total_events == 10

    def test_rotation_by_size(self, tmp_path: Path) -> None:
        writer = LogWriter(
            tmp_path, passphrase="p",
            rotation_size_bytes=200,
            rotation_age_seconds=9999,
        )
        writer.start_session(SessionInfo.create("pynput"))
        for i in range(50):
            writer.write_event(KeyEvent.now(f"key_{i}", window_title="App" * 20))
        writer.close()

        files = list(tmp_path.glob("*.enc"))
        assert len(files) > 1


class TestLogReaderValidation:
    def test_bad_magic_raises(self, tmp_path: Path) -> None:
        bad_file = tmp_path / "bad.enc"
        bad_file.write_text('{"magic": "WRONG", "version": 1, "salt": "AAAA"}\n')

        reader = LogReader(bad_file, passphrase="x")
        try:
            list(reader.events())
            assert False, "should have raised"
        except ValueError as e:
            assert "bad magic" in str(e)
