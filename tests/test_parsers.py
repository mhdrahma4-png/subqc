"""SRT and WebVTT parsing."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from subqc.parsers import (
    decode_bytes,
    detect_format,
    load_file,
    parse_srt,
    parse_vtt,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class SrtTest(unittest.TestCase):
    def test_reads_cues_in_order(self):
        result = parse_srt((FIXTURES / "clean.srt").read_text(encoding="utf-8"))
        self.assertEqual(result.format, "srt")
        self.assertEqual(len(result.cues), 3)
        self.assertEqual(result.warnings, [])
        first = result.cues[0]
        self.assertEqual(first.position, 1)
        self.assertEqual(first.index, 1)
        self.assertEqual(first.start_ms, 1_000)
        self.assertEqual(first.end_ms, 3_500)
        self.assertEqual(first.lines, ("Hello there.",))

    def test_keeps_multiline_text(self):
        result = parse_srt((FIXTURES / "clean.srt").read_text(encoding="utf-8"))
        self.assertEqual(result.cues[1].lines, ("Second line", "stays short."))

    def test_crlf_and_bom(self):
        text = "\ufeff1\r\n00:00:01,000 --> 00:00:02,000\r\nHi\r\n"
        result = parse_srt(text)
        self.assertEqual(len(result.cues), 1)
        self.assertEqual(result.cues[0].lines, ("Hi",))

    def test_missing_index_is_reported_as_none(self):
        text = "00:00:01,000 --> 00:00:02,000\nHi\n"
        result = parse_srt(text)
        self.assertEqual(result.cues[0].index, None)
        self.assertEqual(result.cues[0].position, 1)

    def test_block_without_timing_is_skipped_with_warning(self):
        result = parse_srt((FIXTURES / "broken.srt").read_text(encoding="utf-8"))
        self.assertEqual(len(result.cues), 2)
        self.assertEqual(len(result.warnings), 1)
        self.assertIn("line 5", result.warnings[0])

    def test_bad_timestamp_is_skipped_with_warning(self):
        text = "1\n00:00:99,000 --> 00:00:02,000\nHi\n"
        result = parse_srt(text)
        self.assertEqual(result.cues, [])
        self.assertEqual(len(result.warnings), 1)

    def test_source_line_points_at_timing(self):
        text = "1\n00:00:01,000 --> 00:00:02,000\nHi\n"
        self.assertEqual(parse_srt(text).cues[0].source_line, 2)


class VttTest(unittest.TestCase):
    def setUp(self):
        self.result = parse_vtt((FIXTURES / "messy.vtt").read_text(encoding="utf-8"))

    def test_skips_note_blocks(self):
        self.assertEqual(len(self.result.cues), 3)

    def test_reads_dotted_timestamps(self):
        self.assertEqual(self.result.cues[0].start_ms, 1_000)
        self.assertEqual(self.result.cues[0].end_ms, 4_000)

    def test_ignores_cue_settings(self):
        self.assertEqual(self.result.cues[0].end_ms, 4_000)

    def test_cue_identifier_is_skipped(self):
        self.assertEqual(self.result.cues[0].lines, ("<v Roger>Hello from the interview.</v>",))

    def test_missing_header_warns(self):
        result = parse_vtt("00:00:01.000 --> 00:00:02.000\nHi\n")
        self.assertEqual(len(result.cues), 1)
        self.assertIn("WEBVTT", result.warnings[0])

    def test_empty_file_warns(self):
        result = parse_vtt("")
        self.assertEqual(result.cues, [])
        self.assertTrue(result.warnings)


class DecodeTest(unittest.TestCase):
    def test_utf8_with_bom(self):
        text, encoding = decode_bytes("hi".encode("utf-8-sig"))
        self.assertEqual(text, "hi")
        self.assertEqual(encoding, "utf-8-sig")

    def test_utf16_by_bom(self):
        text, encoding = decode_bytes("hi".encode("utf-16"))
        self.assertEqual(text, "hi")
        self.assertEqual(encoding, "utf-16")

    def test_arabic_windows_1256(self):
        text, encoding = decode_bytes("مرحبا".encode("cp1256"))
        self.assertEqual(text, "مرحبا")
        self.assertEqual(encoding, "cp1256")


class DetectFormatTest(unittest.TestCase):
    def test_suffix_wins(self):
        self.assertEqual(detect_format("a.vtt", "1\n00:00:01,000 --> 00:00:02,000\nHi"), "vtt")
        self.assertEqual(detect_format("a.srt", "WEBVTT\n"), "srt")

    def test_sniffs_contents_without_suffix(self):
        self.assertEqual(detect_format("a.txt", "WEBVTT\n\n"), "vtt")
        self.assertEqual(detect_format("a.txt", "1\n00:00:01,000 --> 00:00:02,000\nHi"), "srt")


class LoadFileTest(unittest.TestCase):
    def test_loads_clean_fixture(self):
        result = load_file(FIXTURES / "clean.srt")
        self.assertEqual(result.format, "srt")
        self.assertEqual(len(result.cues), 3)


if __name__ == "__main__":
    unittest.main()
