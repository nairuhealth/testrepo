"""Unit tests for the duration parser and formatter."""

from __future__ import annotations

import unittest
from datetime import timedelta

from duration import DurationError, format_duration, parse_duration, to_timedelta

_MILLISECOND = 1
_SECOND = 1000
_MINUTE = 60 * _SECOND
_HOUR = 60 * _MINUTE
_DAY = 24 * _HOUR
_WEEK = 7 * _DAY
_MAX_MILLISECONDS = 1000 * 366 * _DAY


class ParseDurationTests(unittest.TestCase):
    def test_single_units(self) -> None:
        cases = {
            "0ms": 0,
            "1ms": _MILLISECOND,
            "1s": _SECOND,
            "1m": _MINUTE,
            "1h": _HOUR,
            "1d": _DAY,
            "1w": _WEEK,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_duration(text), expected)

    def test_milliseconds_are_not_read_as_minutes(self) -> None:
        self.assertEqual(parse_duration("1ms"), 1)
        self.assertEqual(parse_duration("1m"), _MINUTE)
        self.assertEqual(parse_duration("1m1s"), _MINUTE + _SECOND)
        self.assertEqual(parse_duration("2ms"), 2)

    def test_combined_units_sum_in_any_order(self) -> None:
        expected = _HOUR + 30 * _MINUTE + 15 * _SECOND + 250
        self.assertEqual(parse_duration("1h30m15s250ms"), expected)
        self.assertEqual(parse_duration("250ms15s30m1h"), expected)
        self.assertEqual(parse_duration("1h1h"), 2 * _HOUR)

    def test_case_and_whitespace_are_ignored(self) -> None:
        expected = parse_duration("1h30m15s250ms")
        self.assertEqual(parse_duration("  1H 30M 15S 250MS  "), expected)
        self.assertEqual(parse_duration("1 h 30 m"), _HOUR + 30 * _MINUTE)
        self.assertEqual(parse_duration("1h\t30m"), _HOUR + 30 * _MINUTE)

    def test_leading_zeros_beyond_the_coefficient_limit_still_count_the_value(self) -> None:
        self.assertEqual(parse_duration("0" * 20 + "1ms"), 1)

    def test_leading_zeros_do_not_change_the_value(self) -> None:
        self.assertEqual(parse_duration("0001s"), _SECOND)
        self.assertEqual(parse_duration("0s"), 0)
        self.assertEqual(parse_duration("0w0d0h0m0s0ms"), 0)

    def test_accepts_the_maximum_span(self) -> None:
        self.assertEqual(parse_duration("366000d"), _MAX_MILLISECONDS)

    def test_rejects_empty_and_malformed_text(self) -> None:
        rejected = [
            "",
            "   ",
            "1",
            "h",
            "1.5h",
            "-1s",
            "+1s",
            "1x",
            "1h2",
            "1h-2m",
            "about 1h",
            "1e3s",
            "１s",
            "1ｓ",
        ]
        for text in rejected:
            with self.subTest(text=text):
                with self.assertRaises(DurationError):
                    parse_duration(text)

    def test_rejects_non_strings(self) -> None:
        for value in (None, 10, b"1s", 1.5):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    parse_duration(value)  # type: ignore[arg-type]

    def test_rejects_values_past_the_maximum(self) -> None:
        with self.assertRaisesRegex(DurationError, "supported range"):
            parse_duration("366001d")
        with self.assertRaisesRegex(DurationError, "supported range"):
            parse_duration("366000d1ms")

    def test_rejects_an_overlong_coefficient(self) -> None:
        with self.assertRaisesRegex(DurationError, "supported range"):
            parse_duration("1" + "0" * 15 + "ms")
        with self.assertRaisesRegex(DurationError, "invalid"):
            parse_duration("1" + "0" * 15 + "x")

    def test_rejects_input_longer_than_128_characters(self) -> None:
        self.assertEqual(parse_duration("1s" + " " * 126), _SECOND)
        with self.assertRaisesRegex(DurationError, "128"):
            parse_duration("1s" + " " * 127)
        with self.assertRaisesRegex(DurationError, "128"):
            parse_duration("1s" + "\u00a0" * 127)

    def test_unicode_whitespace_matches_ascii_whitespace(self) -> None:
        expected = parse_duration("1h30m15s250ms")
        spaces = (
            " ",
            "\t",
            "\n",
            "\r",
            "\f",
            "\v",
            "\u00a0",  # no-break space
            "\u0085",  # next line
            "\u1680",  # ogham space mark
            "\u2000",  # en quad
            "\u2003",  # em space
            "\u2009",  # thin space
            "\u2028",  # line separator
            "\u2029",  # paragraph separator
            "\u202f",  # narrow no-break space
            "\u205f",  # medium mathematical space
            "\u3000",  # ideographic space
        )
        for space in spaces:
            padded = f"{space}1{space}h{space}30{space}m{space}15{space}s{space}250{space}ms{space}"
            with self.subTest(space=hex(ord(space))):
                self.assertEqual(parse_duration(padded), expected)
                self.assertEqual(parse_duration(f"1{space}ms"), 1)
                self.assertEqual(parse_duration(f"2{space}h"), 2 * _HOUR)

    def test_unicode_whitespace_only_is_empty(self) -> None:
        for text in ("", "   ", "\u00a0", "\u00a0 \t\u3000", "\u2028\u2029"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(DurationError, "empty"):
                    parse_duration(text)

    def test_rejects_whitespace_inside_a_number_or_unit(self) -> None:
        for text in ("1 0s", "1\u00a00s", "1m s", "1m\u00a0s", "1\u00a0m\u00a0s"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(DurationError, "invalid"):
                    parse_duration(text)

    def test_rejects_nonspacing_and_non_ascii_lookalikes(self) -> None:
        rejected = (
            "1\u200bs",  # zero-width space
            "1\u200cs",  # zero-width non-joiner
            "1\u200ds",  # zero-width joiner
            "1\ufeffs",  # byte order mark
            "1\u2060s",  # word joiner
            "1\ud800s",  # lone surrogate
            "1\u00a0ｓ",  # no-break space then fullwidth s
            "１\u00a0s",  # fullwidth digit
            "1😀s",
            "1h\u200b30m",
        )
        for text in rejected:
            with self.subTest(text=text):
                with self.assertRaises(DurationError):
                    parse_duration(text)

    def test_millisecond_unit_stays_intact_around_whitespace(self) -> None:
        self.assertEqual(parse_duration("1 Ms"), 1)
        self.assertEqual(parse_duration("1 mS"), 1)
        self.assertEqual(parse_duration("1\u00a0MS"), 1)
        self.assertEqual(parse_duration("1\u3000ms"), 1)


class FormatDurationTests(unittest.TestCase):
    def test_zero_is_zero_seconds(self) -> None:
        self.assertEqual(format_duration(0), "0s")

    def test_uses_the_largest_units_and_omits_zeros(self) -> None:
        self.assertEqual(format_duration(_SECOND + 500), "1s500ms")
        self.assertEqual(format_duration(90 * _MINUTE), "1h30m")
        self.assertEqual(format_duration(7 * _DAY), "1w")
        self.assertEqual(
            format_duration(_WEEK + 2 * _DAY + 3 * _HOUR + 4 * _MINUTE + 5 * _SECOND + 6),
            "1w2d3h4m5s6ms",
        )

    def test_round_trip(self) -> None:
        samples = [
            0,
            1,
            _SECOND,
            90 * _MINUTE,
            _WEEK + _DAY + _HOUR,
            _MAX_MILLISECONDS,
        ]
        for milliseconds in samples:
            with self.subTest(milliseconds=milliseconds):
                self.assertEqual(
                    parse_duration(format_duration(milliseconds)),
                    milliseconds,
                )

    def test_parsed_text_formats_to_its_canonical_form(self) -> None:
        self.assertEqual(format_duration(parse_duration("90m")), "1h30m")
        self.assertEqual(format_duration(parse_duration("0m")), "0s")
        self.assertEqual(format_duration(parse_duration("7d")), "1w")

    def test_rejects_non_integers_including_booleans(self) -> None:
        for value in (True, False, 1.0, "1s", None):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    format_duration(value)  # type: ignore[arg-type]

    def test_rejects_out_of_range_counts(self) -> None:
        with self.assertRaises(DurationError):
            format_duration(-1)
        with self.assertRaises(DurationError):
            format_duration(_MAX_MILLISECONDS + 1)


class ToTimedeltaTests(unittest.TestCase):
    def test_matches_parse_duration(self) -> None:
        self.assertEqual(to_timedelta("1h30m"), timedelta(hours=1, minutes=30))
        self.assertEqual(to_timedelta("1500ms"), timedelta(milliseconds=1500))
        self.assertEqual(to_timedelta("0s"), timedelta(0))

    def test_propagates_parse_errors(self) -> None:
        with self.assertRaises(DurationError):
            to_timedelta("later")
        with self.assertRaises(TypeError):
            to_timedelta(None)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
