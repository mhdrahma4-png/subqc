"""Timestamp parsing and formatting for SRT and WebVTT files."""

from __future__ import annotations

import re

_TS_RE = re.compile(r"^(?:(\d+):)?(\d{1,2}):(\d{1,2})[.,](\d{1,3})$")


def parse_timestamp(value: str) -> int:
    """Return milliseconds for an SRT or WebVTT timestamp.

    Accepts ``00:01:02,500`` and ``00:01:02.500``, with or without hours.
    """
    match = _TS_RE.match(value.strip())
    if match is None:
        raise ValueError(f"not a timestamp: {value!r}")
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2))
    seconds = int(match.group(3))
    if minutes > 59 or seconds > 59:
        raise ValueError(f"out of range timestamp: {value!r}")
    millis = int(match.group(4).ljust(3, "0"))
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis


def format_timestamp(ms: int, separator: str = ",") -> str:
    """Format milliseconds as ``HH:MM:SS,mmm`` (or with a dot for WebVTT)."""
    if ms < 0:
        raise ValueError("cannot format a negative timestamp")
    hours, rest = divmod(ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, millis = divmod(rest, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{separator}{millis:03d}"
