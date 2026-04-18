"""Abstract base for capture backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable

from keyscope.models import KeyEvent


class CaptureBackend(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def platform_supported(self) -> bool: ...

    @abstractmethod
    def start(self, callback: Callable[[KeyEvent], None]) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...
