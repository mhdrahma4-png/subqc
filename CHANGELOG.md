# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[semantic versioning](https://semver.org/).

## [0.1.0] - 2026-12-14

First release.

### Added

- SRT and WebVTT parsing, with encoding detection for UTF-8, UTF-16 and Arabic
  Windows-1256 files.
- Checks for overlapping cues, zero or negative durations, empty cues, reading
  speed, cue and line length, gaps, duplicate cues, out-of-order cues, cue
  numbering and unbalanced brackets.
- Presets for general video work, broadcast delivery, vertical video and rough
  cuts, with per-run overrides.
- Text, JSON and GitHub Actions output.
- `--fix` for whitespace, empty cues and cue numbering.
- 65 tests and synthetic fixtures.
