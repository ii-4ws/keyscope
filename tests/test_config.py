"""Tests for config loader."""

from __future__ import annotations

from pathlib import Path

from keyscope.config import Config


class TestConfig:
    def test_defaults(self) -> None:
        c = Config()
        assert c.backend == "auto"
        assert c.rotation_size_mb == 5
        assert c.clipboard_enabled is True

    def test_rotation_bytes(self) -> None:
        c = Config(rotation_size_mb=10)
        assert c.rotation_size_bytes == 10 * 1024 * 1024

    def test_rotation_seconds(self) -> None:
        c = Config(rotation_age_minutes=30)
        assert c.rotation_age_seconds == 1800

    def test_load_from_yaml(self, tmp_path: Path) -> None:
        cfg_file = tmp_path / "config.yaml"
        cfg_file.write_text(
            "backend: pynput\nrotation_size_mb: 10\nclipboard_enabled: false\n"
        )
        c = Config.load(cfg_file)
        assert c.backend == "pynput"
        assert c.rotation_size_mb == 10
        assert c.clipboard_enabled is False

    def test_load_missing_file_returns_defaults(self) -> None:
        c = Config.load("/tmp/nonexistent_keyscope_config.yaml")
        assert c.backend == "auto"

    def test_load_ignores_unknown_keys(self, tmp_path: Path) -> None:
        cfg_file = tmp_path / "config.yaml"
        cfg_file.write_text("backend: evdev\nfoo: bar\n")
        c = Config.load(cfg_file)
        assert c.backend == "evdev"
