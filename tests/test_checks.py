"""The checks themselves."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from subqc.checks import PRESETS, check_cues, char_count, visible_text
from subqc.model import Cue


def cue(position, start, end, *lines, index=None):
    return Cue(
        position=position,
        start_ms=start,
        end_ms=end,
        lines=tuple(lines),
        source_line=1,
        index=position if index is None else index,
    )


def codes(issues):
    return [issue.code for issue in issues]


class SingleCueTest(unittest.TestCase):
    def setUp(self):
        self.preset = PRESETS["default"]

    def test_clean_cue_has_no_issues(self):
        issues = check_cues([cue(1, 1_000, 4_000, "Hello there.")], self.preset)
        self.assertEqual(issues, [])

    def test_empty_cue(self):
        issues = check_cues([cue(1, 1_000, 4_000, "   ")], self.preset)
        self.assertIn("EMPTY", codes(issues))
        self.assertEqual(issues[0].severity, "error")

    def test_zero_duration(self):
        issues = check_cues([cue(1, 4_000, 4_000, "Hi")], self.preset)
        self.assertIn("DURATION", codes(issues))

    def test_negative_duration(self):
        issues = check_cues([cue(1, 5_000, 4_000, "Hi")], self.preset)
        self.assertIn("DURATION", codes(issues))

    def test_short_cue(self):
        issues = check_cues([cue(1, 1_000, 1_500, "Hi")], self.preset)
        self.assertIn("SHORT", codes(issues))

    def test_long_cue(self):
        issues = check_cues([cue(1, 1_000, 9_000, "Hi")], self.preset)
        self.assertIn("LONG", codes(issues))

    def test_reading_speed_warning_then_error(self):
        slow = cue(1, 1_000, 3_000, "x" * 50)  # 25 cps against a limit of 20
        issues = check_cues([slow], self.preset)
        cps = [issue for issue in issues if issue.code == "CPS"]
        self.assertEqual(cps[0].severity, "warning")

        fast = cue(1, 1_000, 2_000, "x" * 40)  # 40 cps
        issues = check_cues([fast], self.preset)
        cps = [issue for issue in issues if issue.code == "CPS"]
        self.assertEqual(cps[0].severity, "error")

    def test_cps_ignores_spaces_and_tags(self):
        spaced = cue(1, 1_000, 2_000, "<i>" + "a b " * 10 + "</i>")
        self.assertEqual(char_count(visible_text(spaced)), 20)
        self.assertEqual(check_cues([spaced], self.preset), [])

    def test_too_many_lines(self):
        issues = check_cues([cue(1, 1_000, 4_000, "one", "two", "three")], self.preset)
        self.assertIn("LINES", codes(issues))

    def test_line_too_long(self):
        issues = check_cues([cue(1, 1_000, 4_000, "word " * 12)], self.preset)
        self.assertIn("LINE-LENGTH", codes(issues))

    def test_unbalanced_brackets(self):
        issues = check_cues([cue(1, 1_000, 4_000, "(laughter and [music]")], self.preset)
        self.assertIn("BRACKETS", codes(issues))

    def test_trailing_whitespace_is_info(self):
        issues = check_cues([cue(1, 1_000, 4_000, "Hi ")], self.preset)
        self.assertIn("WHITESPACE", codes(issues))
        self.assertEqual(issues[0].severity, "info")

    def test_double_space_is_info(self):
        issues = check_cues([cue(1, 1_000, 4_000, "Hi  there")], self.preset)
        self.assertIn("WHITESPACE", codes(issues))


class SequenceTest(unittest.TestCase):
    def setUp(self):
        self.preset = PRESETS["default"]

    def test_overlap_is_an_error(self):
        cues = [cue(1, 1_000, 4_000, "First"), cue(2, 3_500, 6_000, "Second")]
        issues = check_cues(cues, self.preset)
        overlap = [issue for issue in issues if issue.code == "OVERLAP"]
        self.assertEqual(len(overlap), 1)
        self.assertEqual(overlap[0].severity, "error")
        self.assertIn("500 ms", overlap[0].message)

    def test_back_to_back_cues_do_not_overlap(self):
        cues = [cue(1, 1_000, 4_000, "First"), cue(2, 4_000, 6_000, "Second")]
        self.assertNotIn("OVERLAP", codes(check_cues(cues, self.preset)))

    def test_small_gap_warns(self):
        cues = [cue(1, 1_000, 4_000, "First"), cue(2, 4_010, 6_000, "Second")]
        self.assertIn("GAP", codes(check_cues(cues, self.preset)))

    def test_gap_check_off_in_shorts_preset(self):
        cues = [cue(1, 1_000, 4_000, "First"), cue(2, 4_010, 6_000, "Second")]
        self.assertNotIn("GAP", codes(check_cues(cues, PRESETS["shorts"])))

    def test_duplicate_cue(self):
        cues = [cue(1, 1_000, 4_000, "Same"), cue(2, 1_000, 4_000, "Same")]
        self.assertIn("DUPLICATE", codes(check_cues(cues, self.preset)))

    def test_out_of_order(self):
        cues = [cue(1, 5_000, 7_000, "First"), cue(2, 1_000, 3_000, "Second")]
        self.assertIn("ORDER", codes(check_cues(cues, self.preset)))

    def test_numbering_mismatch(self):
        cues = [cue(1, 1_000, 4_000, "First", index=1), cue(2, 5_000, 7_000, "Second", index=5)]
        issues = check_cues(cues, self.preset)
        self.assertIn("NUMBERING", codes(issues))

    def test_duplicate_number(self):
        cues = [cue(1, 1_000, 4_000, "First", index=1), cue(2, 5_000, 7_000, "Second", index=1)]
        issues = [issue for issue in check_cues(cues, self.preset) if issue.code == "NUMBERING"]
        self.assertEqual(len(issues), 2)

    def test_issues_are_sorted_by_time(self):
        cues = [cue(1, 1_000, 4_000, "First"), cue(2, 3_500, 6_000, "Second")]
        issues = check_cues(cues, self.preset)
        self.assertEqual(issues, sorted(issues, key=lambda issue: issue.sort_key))

    def test_preset_overrides_are_honoured(self):
        from dataclasses import replace

        strict = replace(PRESETS["default"], max_cps=5.0)
        issues = check_cues([cue(1, 1_000, 4_000, "This is a normal line.")], strict)
        self.assertIn("CPS", codes(issues))


if __name__ == "__main__":
    unittest.main()
