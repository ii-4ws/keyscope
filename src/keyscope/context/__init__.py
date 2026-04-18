"""Context tracking — window titles and clipboard."""

from keyscope.context.clipboard import ClipboardWatcher
from keyscope.context.window import get_active_window

__all__ = ["ClipboardWatcher", "get_active_window"]
