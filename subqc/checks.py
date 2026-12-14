"""The checks subqc runs over parsed cues."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence

from .model import Cue

TAG_RE = re.compile(r"<[^>]*>|\{\\[^}]*\}")
SPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class Preset:
    """A set of limits to check against."""

    name: str
    max_cps: float
    max_line_chars: int
    max_lines: int
    min_duration_ms: int
    max_duration_ms: int
    min_gap_ms: int
    summary: str


PRESETS = {
    "default": Preset(
        "default", 20.0, 42, 2, 833, 7000, 83, "Balanced limits for general video work."
    ),
    "broadcast": Preset(
        "broadcast", 17.0, 37, 2, 1000, 7000, 83, "Tighter limits for broadcast and client delivery."
    ),
    "shorts": Preset(
        "shorts", 17.0, 32, 2, 700, 5000, 0, "Vertical and social video, where lines must stay short."
    ),
    "relaxed": Preset(
        "relaxed", 25.0, 50, 3, 500, 10000, 40, "Only the worst cases, for rough cuts."
    ),
}


@dataclass(frozen=True)
class Issue:
    """One finding about one cue."""

    code: str
    severity: str
    message: str
    cue: Cue | None = None

    @property
    def sort_key(self) -> tuple[int, int, str]:
        if self.cue is None:
            return (0, -1, self.code)
        return (1, self.cue.start_ms, self.code)


def strip_tags(line: str) -> str:
    """Drop WebVTT markup and ASS override tags so only words are measured."""
    return TAG_RE.sub("", line)


def visible_text(cue: Cue) -> str:
    """The words a viewer actually reads in this cue."""
    return "\n".join(strip_tags(line) for line in cue.lines).strip()


def char_count(text: str) -> int:
    """Characters a viewer reads, ignoring spaces and line breaks."""
    return len(SPACE_RE.sub("", text))


def check_cues(cues: Sequence[Cue], preset: Preset) -> list[Issue]:
    """Run every check and return the issues in reading order."""
    issues: list[Issue] = []
    for cue in cues:
        issues.extend(_check_cue(cue, preset))
    issues.extend(_check_sequence(cues, preset))
    issues.sort(key=lambda issue: issue.sort_key)
    return issues


def _check_cue(cue: Cue, preset: Preset) -> list[Issue]:
    issues: list[Issue] = []
    text = visible_text(cue)
    duration = cue.duration_ms

    if not text:
        issues.append(Issue("EMPTY", "error", "cue has no text", cue))

    if duration <= 0:
        issues.append(
            Issue(
                "DURATION",
                "error",
                f"cue lasts {duration} ms; the end must come after the start",
                cue,
            )
        )
    else:
        if duration < preset.min_duration_ms:
            issues.append(
                Issue(
                    "SHORT",
                    "warning",
                    f"cue lasts {duration} ms, below the {preset.min_duration_ms} ms minimum",
                    cue,
                )
            )
        if duration > preset.max_duration_ms:
            issues.append(
                Issue(
                    "LONG",
                    "warning",
                    f"cue lasts {duration} ms, above the {preset.max_duration_ms} ms maximum",
                    cue,
                )
            )
        if text:
            cps = char_count(text) / (duration / 1000)
            if cps > preset.max_cps:
                severity = "error" if cps > preset.max_cps * 1.5 else "warning"
                issues.append(
                    Issue(
                        "CPS",
                        severity,
                        f"reading speed is {cps:.1f} characters per second, above the {preset.max_cps:g} limit",
                        cue,
                    )
                )

    visible_lines = [strip_tags(line).strip() for line in cue.lines]
    visible_lines = [line for line in visible_lines if line]
    if len(visible_lines) > preset.max_lines:
        issues.append(
            Issue(
                "LINES",
                "warning",
                f"{len(visible_lines)} lines, above the {preset.max_lines} line limit",
                cue,
            )
        )
    for line in visible_lines:
        if len(line) > preset.max_line_chars:
            issues.append(
                Issue(
                    "LINE-LENGTH",
                    "warning",
                    f"line of {len(line)} characters is longer than {preset.max_line_chars}: {line[:60]!r}",
                    cue,
                )
            )
            break

    if any(line != line.rstrip() for line in cue.lines):
        issues.append(Issue("WHITESPACE", "info", "line ends with whitespace", cue))
    joined = " ".join(visible_lines)
    if "  " in joined:
        issues.append(Issue("WHITESPACE", "info", "text has a double space", cue))
    if joined.count("[") != joined.count("]") or joined.count("(") != joined.count(")"):
        issues.append(Issue("BRACKETS", "warning", "brackets are unbalanced", cue))

    return issues


def _check_sequence(cues: Sequence[Cue], preset: Preset) -> list[Issue]:
    issues: list[Issue] = []
    seen_index: dict[int, int] = {}
    previous: Cue | None = None

    for cue in cues:
        if cue.index is not None:
            if cue.index in seen_index:
                issues.append(
                    Issue(
                        "NUMBERING",
                        "warning",
                        f"cue number {cue.index} was already used by cue {seen_index[cue.index]}",
                        cue,
                    )
                )
            else:
                seen_index[cue.index] = cue.position
            if cue.index != cue.position:
                issues.append(
                    Issue(
                        "NUMBERING",
                        "warning",
                        f"cue number {cue.index} does not match its position {cue.position}",
                        cue,
                    )
                )

        if previous is not None:
            if cue.start_ms < previous.start_ms:
                issues.append(
                    Issue("ORDER", "warning", f"starts before cue {previous.position}", cue)
                )
            duplicate = (
                cue.start_ms == previous.start_ms
                and cue.end_ms == previous.end_ms
                and visible_text(cue) == visible_text(previous)
            )
            if duplicate:
                issues.append(
                    Issue(
                        "DUPLICATE",
                        "warning",
                        f"same timing and text as cue {previous.position}",
                        cue,
                    )
                )
            elif cue.start_ms < previous.end_ms:
                overlap = previous.end_ms - cue.start_ms
                issues.append(
                    Issue(
                        "OVERLAP",
                        "error",
                        f"overlaps cue {previous.position} by {overlap} ms",
                        cue,
                    )
                )
            else:
                gap = cue.start_ms - previous.end_ms
                if preset.min_gap_ms and gap < preset.min_gap_ms:
                    issues.append(
                        Issue(
                            "GAP",
                            "warning",
                            f"gap of {gap} ms after cue {previous.position} is below the {preset.min_gap_ms} ms minimum",
                            cue,
                        )
                    )
        previous = cue

    return issues


def count_severities(issues: Sequence[Issue]) -> tuple[int, int, int]:
    """Return (errors, warnings, info) counts."""
    errors = sum(1 for issue in issues if issue.severity == "error")
    warnings = sum(1 for issue in issues if issue.severity == "warning")
    infos = sum(1 for issue in issues if issue.severity == "info")
    return errors, warnings, infos
