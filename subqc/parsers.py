"""Read SRT and WebVTT files into cues.

Parsing is forgiving on purpose. A file with one broken block still gets
checked, and the broken block is reported instead of stopping the run.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .model import Cue
from .timecode import parse_timestamp

TIMING_RE = re.compile(
    r"^\s*(?P<start>[0-9:.,]+)\s*-->\s*(?P<end>[0-9:.,]+)(?:\s+(?P<settings>\S.*))?\s*$"
)
NUMBER_RE = re.compile(r"^\s*(\d+)\s*$")
VTT_BLOCK_PREFIXES = ("NOTE", "STYLE", "REGION")
SUFFIX_FORMATS = {".srt": "srt", ".vtt": "vtt"}
ENCODINGS = ("utf-8-sig", "cp1256", "latin-1")


@dataclass
class ParseResult:
    """Cues read from one file, plus anything odd about the file itself."""

    format: str
    cues: list[Cue] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def decode_bytes(data: bytes) -> tuple[str, str]:
    """Decode subtitle bytes, preferring UTF-8 and falling back to Arabic legacy."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16"), "utf-16"
    for encoding in ENCODINGS:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("subqc", data, 0, len(data), "no supported encoding")


def detect_format(name: str, text: str) -> str:
    """Pick a parser from the file suffix, then from the file contents."""
    suffix = Path(name).suffix.lower()
    if suffix in SUFFIX_FORMATS:
        return SUFFIX_FORMATS[suffix]
    head = text.lstrip("\ufeff \t\r\n")[:200].upper()
    return "vtt" if head.startswith("WEBVTT") else "srt"


def _blocks(text: str):
    block: list[tuple[int, str]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.replace("\ufeff", "")
        if line.strip():
            block.append((number, line))
        elif block:
            yield block
            block = []
    if block:
        yield block


def parse_srt(text: str) -> ParseResult:
    """Parse SubRip text."""
    result = ParseResult("srt")
    for block in _blocks(text):
        _read_srt_block(block, result)
    return result


def _read_srt_block(block: list[tuple[int, str]], result: ParseResult) -> None:
    timing_at = next(
        (position for position, (_, line) in enumerate(block) if TIMING_RE.match(line)),
        None,
    )
    if timing_at is None:
        result.warnings.append(
            f"line {block[0][0]}: block without a timing line was skipped"
        )
        return
    if timing_at > 1:
        result.warnings.append(
            f"line {block[1][0]}: unexpected text before the timing line"
        )
    index = None
    if timing_at >= 1:
        match = NUMBER_RE.match(block[0][1])
        if match:
            index = int(match.group(1))
        elif timing_at == 1:
            result.warnings.append(f"line {block[0][0]}: cue number is not a number")
    line_no, timing = block[timing_at]
    match = TIMING_RE.match(timing)
    try:
        start = parse_timestamp(match.group("start"))
        end = parse_timestamp(match.group("end"))
    except ValueError as exc:
        result.warnings.append(f"line {line_no}: {exc}; block was skipped")
        return
    result.cues.append(
        Cue(
            position=len(result.cues) + 1,
            start_ms=start,
            end_ms=end,
            lines=tuple(text for _, text in block[timing_at + 1 :]),
            source_line=line_no,
            index=index,
        )
    )


def parse_vtt(text: str) -> ParseResult:
    """Parse WebVTT text, skipping NOTE, STYLE and REGION blocks."""
    result = ParseResult("vtt")
    blocks = list(_blocks(text))
    if not blocks:
        result.warnings.append("file is empty")
        return result
    header = blocks[0]
    if header[0][1].strip().upper().startswith("WEBVTT"):
        blocks = blocks[1:]
    else:
        result.warnings.append(f"line {header[0][0]}: missing WEBVTT header")
    for block in blocks:
        if block[0][1].strip().upper().startswith(VTT_BLOCK_PREFIXES):
            continue
        _read_vtt_block(block, result)
    return result


def _read_vtt_block(block: list[tuple[int, str]], result: ParseResult) -> None:
    timing_at = next(
        (position for position, (_, line) in enumerate(block) if TIMING_RE.match(line)),
        None,
    )
    if timing_at is None:
        result.warnings.append(
            f"line {block[0][0]}: block without a timing line was skipped"
        )
        return
    if timing_at > 1:
        result.warnings.append(
            f"line {block[0][0]}: cue identifier spans several lines; only the first line was ignored"
        )
    line_no, timing = block[timing_at]
    match = TIMING_RE.match(timing)
    try:
        start = parse_timestamp(match.group("start"))
        end = parse_timestamp(match.group("end"))
    except ValueError as exc:
        result.warnings.append(f"line {line_no}: {exc}; block was skipped")
        return
    result.cues.append(
        Cue(
            position=len(result.cues) + 1,
            start_ms=start,
            end_ms=end,
            lines=tuple(text for _, text in block[timing_at + 1 :]),
            source_line=line_no,
            index=None,
        )
    )


def load_file(path: Path) -> ParseResult:
    """Read one subtitle file from disk."""
    text, encoding = decode_bytes(path.read_bytes())
    result = parse_srt(text) if detect_format(str(path), text) == "srt" else parse_vtt(text)
    if encoding not in ("utf-8", "utf-8-sig"):
        result.warnings.insert(0, f"decoded as {encoding}, not UTF-8")
    return result
