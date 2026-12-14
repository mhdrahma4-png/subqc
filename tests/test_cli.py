"""End-to-end behaviour of the command line."""

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from subqc.cli import EXIT_CLEAN, EXIT_ISSUES, EXIT_UNREADABLE, main

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main([str(arg) for arg in argv])
    return code, out.getvalue(), err.getvalue()


class TextOutputTest(unittest.TestCase):
    def test_clean_file_exits_zero(self):
        code, out, _ = run(FIXTURES / "clean.srt")
        self.assertEqual(code, EXIT_CLEAN)
        self.assertIn("clean", out)

    def test_overlap_file_exits_one(self):
        code, out, _ = run(FIXTURES / "overlap.srt")
        self.assertEqual(code, EXIT_ISSUES)
        self.assertIn("OVERLAP", out)
        self.assertIn("DURATION", out)

    def test_strict_fails_on_warnings(self):
        code, _, _ = run(FIXTURES / "overlap.srt", "--strict")
        self.assertEqual(code, EXIT_ISSUES)

    def test_unreadable_file_exits_two(self):
        code, _, err = run(FIXTURES / "does-not-exist.srt")
        self.assertEqual(code, EXIT_UNREADABLE)
        self.assertIn("cannot read", err)

    def test_parse_warning_is_shown(self):
        code, out, _ = run(FIXTURES / "broken.srt")
        self.assertIn("without a timing line", out)

    def test_several_files_in_one_run(self):
        code, out, _ = run(FIXTURES / "clean.srt", FIXTURES / "overlap.srt")
        self.assertEqual(code, EXIT_ISSUES)
        self.assertIn("clean.srt", out)
        self.assertIn("overlap.srt", out)


class JsonOutputTest(unittest.TestCase):
    def test_json_shape(self):
        code, out, _ = run(FIXTURES / "overlap.srt", "--format", "json")
        self.assertEqual(code, EXIT_ISSUES)
        payload = json.loads(out)
        self.assertEqual(payload["tool"], "subqc")
        self.assertEqual(payload["version"], "0.1.0")
        self.assertEqual(len(payload["files"]), 1)
        self.assertEqual(payload["files"][0]["cues"], 3)
        found = {issue["code"] for issue in payload["files"][0]["issues"]}
        self.assertIn("OVERLAP", found)
        self.assertGreaterEqual(payload["summary"]["errors"], 2)

    def test_json_is_utf8_not_escaped(self):
        long_arabic = "مرحبا بيكم في القناة النهاردة حنتكلم عن المونتاج والتداول والفيديو"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "arabic.srt"
            path.write_text(
                f"1\n00:00:01,000 --> 00:00:04,000\n{long_arabic}\n", encoding="utf-8"
            )
            code, out, _ = run(path, "--format", "json")
            self.assertIn(code, (EXIT_CLEAN, EXIT_ISSUES))
            self.assertIn("مرحبا", out)


class GithubOutputTest(unittest.TestCase):
    def test_annotations(self):
        code, out, _ = run(FIXTURES / "overlap.srt", "--format", "github")
        self.assertEqual(code, EXIT_ISSUES)
        self.assertIn("::error file=", out)
        self.assertIn("OVERLAP", out)


class OverrideTest(unittest.TestCase):
    def test_cli_override_makes_clean_file_fail(self):
        code, _, _ = run(FIXTURES / "clean.srt", "--max-cps", "1")
        self.assertEqual(code, EXIT_ISSUES)

    def test_preset_choice(self):
        code, _, _ = run(FIXTURES / "clean.srt", "--preset", "relaxed")
        self.assertEqual(code, EXIT_CLEAN)


class FixTest(unittest.TestCase):
    def test_fix_writes_cleaned_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "messy.srt"
            source.write_text(
                "1\n00:00:01,000 --> 00:00:02,000\nFirst  \n\n"
                "2\n00:00:03,000 --> 00:00:04,000\n\n"
                "3\n00:00:05,000 --> 00:00:06,000\nThird\n",
                encoding="utf-8",
            )
            outdir = Path(tmp) / "fixed"
            code, _, err = run(source, "--fix", outdir)
            written = (outdir / "messy.srt").read_text(encoding="utf-8")
            self.assertIn("1 empty cue(s) dropped", err)
            self.assertNotIn("First  \n", written)
            self.assertIn("Third", written)
            self.assertIn("fixed:", err)

    def test_fix_renumbers_cues(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "gaps.srt"
            source.write_text(
                "7\n00:00:01,000 --> 00:00:02,000\nOne\n\n"
                "9\n00:00:03,000 --> 00:00:04,000\nTwo\n",
                encoding="utf-8",
            )
            outdir = Path(tmp) / "fixed"
            run(source, "--fix", outdir)
            written = (outdir / "gaps.srt").read_text(encoding="utf-8")
            self.assertTrue(written.startswith("1\n"))
            self.assertIn("\n2\n", written)


if __name__ == "__main__":
    unittest.main()
