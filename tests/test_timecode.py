"""Timestamp parsing and formatting."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from subqc.timecode import format_timestamp, parse_timestamp


class ParseTimestampTest(unittest.TestCase):
    def test_srt_style(self):
        self.assertEqual(parse_timestamp("00:01:02,500"), 62_500)

    def test_vtt_style(self):
        self.assertEqual(parse_timestamp("00:01:02.500"), 62_500)

    def test_without_hours(self):
        self.assertEqual(parse_timestamp("01:02,250"), 62_250)

    def test_short_fraction_is_padded(self):
        self.assertEqual(parse_timestamp("00:00:01,5"), 1_500)

    def test_surrounding_space_is_ignored(self):
        self.assertEqual(parse_timestamp("  00:00:10,000  "), 10_000)

    def test_rejects_out_of_range(self):
        with self.assertRaises(ValueError):
            parse_timestamp("00:61:00,000")
        with self.assertRaises(ValueError):
            parse_timestamp("00:00:60,000")

    def test_rejects_garbage(self):
        with self.assertRaises(ValueError):
            parse_timestamp("soon")


class FormatTimestampTest(unittest.TestCase):
    def test_round_trip(self):
        for ms in (0, 1, 999, 60_000, 3_599_999, 36_000_000):
            self.assertEqual(parse_timestamp(format_timestamp(ms)), ms)

    def test_vtt_separator(self):
        self.assertEqual(format_timestamp(1_500, separator="."), "00:00:01.500")

    def test_negative_is_refused(self):
        with self.assertRaises(ValueError):
            format_timestamp(-1)


if __name__ == "__main__":
    unittest.main()
