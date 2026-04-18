"""Configuration loader with YAML support and sensible defaults."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Config:
    backend: str = "auto"
    output_dir: str = "./keyscope_logs"
    rotation_size_mb: int = 5
    rotation_age_minutes: int = 60
    clipboard_poll_seconds: float = 2.0
    clipboard_enabled: bool = True
    log_level: str = "INFO"

    @property
    def rotation_size_bytes(self) -> int:
        return self._rotation_size_mb_val * 1024 * 1024

    @property
    def _rotation_size_mb_val(self) -> int:
        return self.rotation_size_mb

    @property
    def rotation_age_seconds(self) -> int:
        return self.rotation_age_minutes * 60

    @classmethod
    def load(cls, path: str | Path | None = None) -> Config:
        candidates = []
        if path:
            candidates.append(Path(path))
        candidates.append(Path.home() / ".config" / "keyscope" / "config.yaml")

        for candidate in candidates:
            if candidate.exists():
                with open(candidate, encoding="utf-8") as fh:
                    data = yaml.safe_load(fh) or {}
                return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

        return cls()
