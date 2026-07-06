"""Cross-platform terminal configuration helpers."""

from __future__ import annotations

import sys
from typing import TextIO


def _configure_stream(stream: TextIO) -> None:
    """Make Unicode output safe without assuming a specific host console."""
    reconfigure = getattr(stream, "reconfigure", None)
    if not callable(reconfigure):
        return
    try:
        # Preserve the encoding negotiated by the parent process so captured
        # output remains decodable. Unsupported glyphs are escaped instead of
        # crashing legacy Windows consoles such as CP1252.
        reconfigure(errors="backslashreplace")
    except (AttributeError, OSError, ValueError):
        # Test capture streams and already-closed streams may reject changes.
        return


def configure_console() -> None:
    """Configure stdout and stderr for deterministic Unicode output."""
    _configure_stream(sys.stdout)
    _configure_stream(sys.stderr)
