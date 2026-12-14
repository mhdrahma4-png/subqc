"""Render findings as text, JSON or GitHub annotations."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Sequence

from . import __version__
from .checks import Issue, count_severities
from .model import Cue
from .timecode import format_timestamp


@dataclass
class FileReport:
    """Everything subqc found in one file."""

    path: str
    format: str
    cues: Sequence[Cue]
    issues: Sequence[Issue]
    parse_warnings: Sequence[str] = ()


def render_text(reports: Sequence[FileReport]) -> str:
    lines = [f"subqc {__version__}"]
    errors = warnings = infos = 0
    for report in reports:
        file_errors, file_warnings, file_infos = count_severities(report.issues)
        errors += file_errors
        warnings += file_warnings
        infos += file_infos
        lines.append("")
        lines.append(
            f"{report.path}  ({report.format}, {len(report.cues)} cues, {len(report.issues)} issues)"
        )
        for warning in report.parse_warnings:
            lines.append(f"  {'note':<7} {'parse':<12} {'-':<24} {warning}")
        for issue in report.issues:
            where = (
                f"cue {issue.cue.position} {format_timestamp(issue.cue.start_ms)}"
                if issue.cue
                else "-"
            )
            lines.append(
                f"  {issue.severity:<7} {issue.code:<12} {where:<24} {issue.message}"
            )
        if not report.issues and not report.parse_warnings:
            lines.append("  clean")
    lines.append("")
    lines.append(f"totals: {errors} errors, {warnings} warnings, {infos} info")
    return "\n".join(lines)


def render_json(reports: Sequence[FileReport]) -> str:
    errors = warnings = infos = 0
    files = []
    for report in reports:
        file_errors, file_warnings, file_infos = count_severities(report.issues)
        errors += file_errors
        warnings += file_warnings
        infos += file_infos
        files.append(
            {
                "path": report.path,
                "format": report.format,
                "cues": len(report.cues),
                "parse_warnings": list(report.parse_warnings),
                "issues": [
                    {
                        "code": issue.code,
                        "severity": issue.severity,
                        "message": issue.message,
                        "cue": issue.cue.position if issue.cue else None,
                        "start_ms": issue.cue.start_ms if issue.cue else None,
                        "end_ms": issue.cue.end_ms if issue.cue else None,
                    }
                    for issue in report.issues
                ],
            }
        )
    payload = {
        "tool": "subqc",
        "version": __version__,
        "files": files,
        "summary": {"errors": errors, "warnings": warnings, "info": infos},
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def render_github(reports: Sequence[FileReport]) -> str:
    """Emit GitHub Actions workflow commands so findings show on the diff."""
    lines: list[str] = []
    for report in reports:
        for warning in report.parse_warnings:
            lines.append(f"::warning file={report.path}::{warning}")
        for issue in report.issues:
            level = {"error": "error", "warning": "warning"}.get(issue.severity, "notice")
            line_no = issue.cue.source_line if issue.cue else 1
            lines.append(
                f"::{level} file={report.path},line={line_no}::{issue.code}: {issue.message}"
            )
    return "\n".join(lines)
