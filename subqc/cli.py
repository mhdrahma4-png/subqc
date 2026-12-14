"""The subqc command line."""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

from . import __version__
from .checks import PRESETS, Preset, check_cues, count_severities
from .fix import clean_cues, render_srt
from .parsers import load_file
from .report import FileReport, render_github, render_json, render_text

EXIT_CLEAN = 0
EXIT_ISSUES = 1
EXIT_UNREADABLE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="subqc",
        description=(
            "Check subtitle files for overlapping cues, unreadable reading "
            "speeds and lines that are too long."
        ),
    )
    parser.add_argument("paths", nargs="+", metavar="FILE", help="SRT or WebVTT file")
    parser.add_argument(
        "--preset",
        choices=sorted(PRESETS),
        default="default",
        help="limit set to apply (default: %(default)s)",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "github"),
        default="text",
        help="output format (default: %(default)s)",
    )
    parser.add_argument("--max-cps", type=float, help="reading speed limit, characters per second")
    parser.add_argument("--max-chars", type=int, help="line length limit")
    parser.add_argument("--max-lines", type=int, help="lines per cue limit")
    parser.add_argument("--min-duration", type=float, help="shortest cue, seconds")
    parser.add_argument("--max-duration", type=float, help="longest cue, seconds")
    parser.add_argument("--min-gap", type=float, help="smallest gap between cues, seconds")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--fix", metavar="DIR", help="write cleaned copies into DIR")
    parser.add_argument("--version", action="version", version=f"subqc {__version__}")
    return parser


def resolve_preset(args: argparse.Namespace) -> Preset:
    """Start from a preset and apply the per-run overrides."""
    preset = PRESETS[args.preset]
    overrides = {}
    if args.max_cps is not None:
        overrides["max_cps"] = args.max_cps
    if args.max_chars is not None:
        overrides["max_line_chars"] = args.max_chars
    if args.max_lines is not None:
        overrides["max_lines"] = args.max_lines
    if args.min_duration is not None:
        overrides["min_duration_ms"] = round(args.min_duration * 1000)
    if args.max_duration is not None:
        overrides["max_duration_ms"] = round(args.max_duration * 1000)
    if args.min_gap is not None:
        overrides["min_gap_ms"] = round(args.min_gap * 1000)
    return replace(preset, **overrides) if overrides else preset


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    preset = resolve_preset(args)
    reports: list[FileReport] = []
    unreadable = False

    for name in args.paths:
        path = Path(name)
        try:
            result = load_file(path)
        except OSError as exc:
            print(f"subqc: cannot read {name}: {exc.strerror or exc}", file=sys.stderr)
            unreadable = True
            continue
        except UnicodeDecodeError:
            print(f"subqc: cannot decode {name}; save it as UTF-8 and try again", file=sys.stderr)
            unreadable = True
            continue
        issues = check_cues(result.cues, preset)
        reports.append(
            FileReport(
                path=str(path),
                format=result.format,
                cues=result.cues,
                issues=issues,
                parse_warnings=result.warnings,
            )
        )
        if args.fix:
            _write_fixed(path, result.cues, Path(args.fix))

    if args.format == "json":
        print(render_json(reports))
    elif args.format == "github":
        output = render_github(reports)
        if output:
            print(output)
    else:
        print(render_text(reports))

    if unreadable:
        return EXIT_UNREADABLE
    errors = sum(count_severities(report.issues)[0] for report in reports)
    warnings = sum(count_severities(report.issues)[1] for report in reports)
    if errors or (args.strict and warnings):
        return EXIT_ISSUES
    return EXIT_CLEAN


def _write_fixed(path: Path, cues, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{path.stem}.srt"
    cleaned = clean_cues(cues)
    target.write_text(render_srt(cleaned), encoding="utf-8")
    dropped = len(cues) - len(cleaned)
    note = f", {dropped} empty cue(s) dropped" if dropped else ""
    print(f"fixed: wrote {target} ({len(cleaned)} cues{note})", file=sys.stderr)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
