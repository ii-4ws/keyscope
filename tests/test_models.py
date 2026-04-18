from keyscope.models import ClipboardEvent, KeyEvent, SessionInfo


class TestKeyEvent:
    def test_to_dict_round_trip(self) -> None:
        ev = KeyEvent(
            timestamp="2026-01-01T00:00:00+00:00",
            key="a",
            modifiers=["shift"],
            window_title="Firefox",
            window_pid=1234,
        )
        d = ev.to_dict()
        assert d["type"] == "key"
        assert d["key"] == "a"
        restored = KeyEvent.from_dict(d)
        assert restored == ev

    def test_now_factory(self) -> None:
        ev = KeyEvent.now("b", modifiers=["ctrl"], window_title="Terminal")
        assert ev.key == "b"
        assert ev.modifiers == ["ctrl"]
        assert ev.timestamp  # non-empty ISO string

    def test_defaults(self) -> None:
        ev = KeyEvent(timestamp="t", key="x")
        assert ev.modifiers == []
        assert ev.window_title == ""
        assert ev.window_pid is None

    def test_from_dict_missing_optional(self) -> None:
        d = {"type": "key", "timestamp": "t", "key": "z"}
        ev = KeyEvent.from_dict(d)
        assert ev.key == "z"
        assert ev.modifiers == []
        assert ev.window_pid is None


class TestClipboardEvent:
    def test_round_trip(self) -> None:
        ev = ClipboardEvent(
            timestamp="2026-01-01T00:00:00+00:00",
            content_hash="abc123",
            content_preview="hello world",
        )
        d = ev.to_dict()
        assert d["type"] == "clipboard"
        restored = ClipboardEvent.from_dict(d)
        assert restored == ev

    def test_now_factory(self) -> None:
        ev = ClipboardEvent.now("sha256hash", "preview text")
        assert ev.content_hash == "sha256hash"


class TestSessionInfo:
    def test_create(self) -> None:
        s = SessionInfo.create("evdev")
        assert s.backend_name == "evdev"
        assert s.version == "0.1.0"
        assert s.hostname  # non-empty

    def test_round_trip(self) -> None:
        s = SessionInfo.create("pynput")
        d = s.to_dict()
        assert d["type"] == "session"
        restored = SessionInfo.from_dict(d)
        assert restored == s
