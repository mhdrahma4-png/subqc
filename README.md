# subqc

A small command line checker for subtitle files (SRT and WebVTT). It finds the
problems editors fix by hand at the end of a job: cues that overlap, reading
speeds a viewer cannot follow, lines that are too long for the screen, and
timing that does not make sense.

No dependencies. Python 3.9 or newer. It runs straight from a clone.

## Quick start

```console
$ git clone https://github.com/mhdrahma4-png/subqc.git
$ cd subqc
$ python3 -m subqc examples/demo.srt
```

```
subqc 0.1.0

examples/demo.srt  (srt, 5 cues, 10 issues)
  warning LINE-LENGTH  cue 1 00:00:00,500       line of 49 characters is longer than 42: 'مرحبا بيكم في القناة، النهاردة حنتكلم عن المونتاج'
  error   OVERLAP      cue 2 00:00:03,000       overlaps cue 1 by 200 ms
  error   DURATION     cue 3 00:00:06,500       cue lasts 0 ms; the end must come after the start
  error   EMPTY        cue 3 00:00:06,500       cue has no text
  warning GAP          cue 3 00:00:06,500       gap of 0 ms after cue 2 is below the 83 ms minimum
  warning SHORT        cue 4 00:00:07,000       cue lasts 400 ms, below the 833 ms minimum
  warning CPS          cue 5 00:00:07,300       reading speed is 22.5 characters per second, above the 20 limit
  warning LINE-LENGTH  cue 5 00:00:07,300       line of 210 characters is longer than 42: 'This cue stays on screen for almost eight seconds and carrie'
  warning LONG         cue 5 00:00:07,300       cue lasts 7700 ms, above the 7000 ms maximum
  error   OVERLAP      cue 5 00:00:07,300       overlaps cue 4 by 100 ms

totals: 4 errors, 6 warnings, 0 info
```

A clean file exits quietly:

```console
$ python3 -m subqc examples/clean.srt
subqc 0.1.0

examples/clean.srt  (srt, 2 cues, 0 issues)
  clean

totals: 0 errors, 0 warnings, 0 info
```

To install it as a command instead of running from the source tree:

```console
$ python3 -m pip install .
$ subqc episode.srt
```

This needs pip and setuptools 61 or newer, which current Python releases ship.
If the install is not an option, `python3 -m subqc` always works from a clone.

## What it checks

| Code | Severity | Meaning |
| --- | --- | --- |
| `OVERLAP` | error | The cue starts before the previous cue ends |
| `DURATION` | error | The cue ends at or before its start |
| `EMPTY` | error | The cue has no text |
| `CPS` | warning, error above 1.5x the limit | Reading speed is above the characters-per-second limit |
| `LONG` | warning | The cue stays on screen longer than the maximum |
| `SHORT` | warning | The cue is shorter than the minimum |
| `LINES` | warning | More lines than the limit allows |
| `LINE-LENGTH` | warning | A line is longer than the character limit |
| `GAP` | warning | The gap after the previous cue is below the minimum |
| `DUPLICATE` | warning | Same timing and text as the previous cue |
| `ORDER` | warning | The cue starts before the previous cue starts |
| `NUMBERING` | warning | Cue numbers are missing, out of step, or reused |
| `BRACKETS` | warning | Square or round brackets are unbalanced |
| `WHITESPACE` | info | Trailing whitespace or a double space |

Reading speed counts the characters a viewer reads, so spaces, line breaks,
`<i>` tags, WebVTT markup and ASS override tags like `{\an8}` are ignored.

## Presets

| Preset | Max CPS | Line chars | Lines | Min duration | Max duration | Min gap |
| --- | --- | --- | --- | --- | --- | --- |
| `default` | 20 | 42 | 2 | 833 ms | 7000 ms | 83 ms |
| `broadcast` | 17 | 37 | 2 | 1000 ms | 7000 ms | 83 ms |
| `shorts` | 17 | 32 | 2 | 700 ms | 5000 ms | off |
| `relaxed` | 25 | 50 | 3 | 500 ms | 10000 ms | 40 ms |

These are working conventions, not a published standard. Check your client's
delivery spec and override whatever differs.

## Tuning a run

```console
$ subqc episode.srt --preset broadcast
$ subqc episode.srt --max-cps 18 --max-chars 38 --max-lines 2
$ subqc episode.srt --min-duration 1.2 --max-duration 6 --min-gap 0.1
```

## Output formats

`--format json` gives the same findings as data, for scripts and dashboards:

```json
{
  "tool": "subqc",
  "version": "0.1.0",
  "files": [
    {
      "path": "examples/demo.srt",
      "format": "srt",
      "cues": 5,
      "parse_warnings": [],
      "issues": [
        {
          "code": "OVERLAP",
          "severity": "error",
          "message": "overlaps cue 1 by 200 ms",
          "cue": 2,
          "start_ms": 3000,
          "end_ms": 6500
        }
      ]
    }
  ],
  "summary": { "errors": 4, "warnings": 6, "info": 0 }
}
```

`--format github` prints GitHub Actions annotations, so findings show on the
pull request diff. In a workflow:

```yaml
- name: Check subtitles
  run: python3 -m subqc subtitles/*.srt --format github
```

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | No errors. Warnings are allowed unless `--strict` is set |
| 1 | Errors found, or warnings found with `--strict` |
| 2 | A file could not be read or decoded |

`--strict` makes warnings fail the run, which is what you want in CI.

## Fixing the safe things

`--fix DIR` writes a cleaned copy of each file into `DIR`: trailing whitespace
trimmed, cues with no text dropped, cue numbers made sequential. It never
changes timing or wording, so overlaps and reading speed still need a human.

```console
$ python3 -m subqc episode.srt --fix fixed/
fixed: wrote fixed/episode.srt (312 cues, 2 empty cue(s) dropped)
```

## Files it reads

SRT (`.srt`) and WebVTT (`.vtt`). Encoding is detected: UTF-8 with or without a
BOM, UTF-16 with a BOM, and Arabic Windows-1256 for older files. A broken block
is reported and skipped instead of stopping the run, so one bad cue does not
hide the rest of the file.

## What it does not do

- It does not check whether subtitles are in sync with the audio, or whether
  the translation is right. It only looks at the file.
- It does not read ASS/SSA, TTML or burned-in captions yet.
- Reading speed is a readability signal, not a rule. A cue over the limit is
  worth a look, not an automatic defect.
- `--fix` does not split long lines or rewrap text. That changes what the
  viewer reads, so it stays a manual decision.

## Development

```console
$ python3 -m unittest discover -s tests -v
```

65 tests cover timestamp parsing, both file formats, every check, the CLI exit
codes and the fix pass. Fixtures are synthetic and live in `tests/fixtures/`.
The package is standard library only, on purpose: it should run on an editor's
machine with nothing installed.

See `CONTRIBUTING.md` for how to add a check.

## License

MIT. See `LICENSE`.
