"""The one data structure subqc passes between its parts."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Cue:
    """A single subtitle cue."""

    position: int
    """1-based order of the cue in the file."""

    start_ms: int
    end_ms: int
    lines: tuple[str, ...]
    source_line: int
    """Line number of the timing line, for editor and CI annotations."""

    index: int | None = None
    """Cue number written in the file, when the file has one."""

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms
