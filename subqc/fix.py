"""Conservative automatic fixes.

Only things that cannot change what a viewer reads: trailing whitespace,
cues with no text, and cue numbering. Timing and wording are never touched.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Sequence

from .checks import visible_text
from .model import Cue
from .timecode import format_timestamp


def clean_cues(cues: Sequence[Cue]) -> list[Cue]:
    """Return cues with whitespace trimmed, empty cues dropped and numbers fixed."""
    cleaned: list[Cue] = []
    for cue in cues:
        lines = [line.rstrip() for line in cue.lines]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        candidate = replace(cue, lines=tuple(lines))
        if not visible_text(candidate):
            continue
        cleaned.append(candidate)
    return [
        replace(cue, position=number, index=number)
        for number, cue in enumerate(cleaned, start=1)
    ]


def render_srt(cues: Sequence[Cue]) -> str:
    """Write cues as SubRip text."""
    blocks = []
    for cue in cues:
        blocks.append(
            "\n".join(
                [
                    str(cue.position),
                    f"{format_timestamp(cue.start_ms)} --> {format_timestamp(cue.end_ms)}",
                    *cue.lines,
                ]
            )
        )
    return "\n\n".join(blocks) + "\n"
