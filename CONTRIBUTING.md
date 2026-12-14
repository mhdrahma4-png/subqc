# Contributing to subqc

Thanks for looking. This is a small tool and it should stay small.

## Running the tests

```console
$ python3 -m unittest discover -s tests -v
```

There is nothing to install. The package uses the Python standard library only,
and a change that adds a dependency needs a good reason.

## Adding a check

1. Write the rule in `subqc/checks.py`. Return an `Issue` with a short code, a
   severity (`error`, `warning` or `info`) and a message that says what is wrong
   and by how much.
2. Add a case to `tests/test_checks.py` with a cue that trips it and one that
   does not.
3. Add the code to the table in `README.md`.
4. If the rule needs a limit, add it to `Preset` and to every entry in
   `PRESETS`, so a preset never silently keeps an old default.

## Reporting a bug

A minimal SRT snippet that reproduces it is worth more than a description. Paste
the file, the command you ran, and what you expected instead.

## Style

- Keep the standard library only.
- Messages are read by editors, not programmers: say "overlaps cue 3 by 200 ms",
  not "temporal intersection detected".
- A check that cannot be explained in one line is probably two checks.
