"""Unit tests for the yes/no parser."""

from __future__ import annotations

import unittest

from yes_no import YesNoError, parse_yes_no


class ParseYesNoTests(unittest.TestCase):
    def test_accepts_the_two_words(self) -> None:
        self.assertIs(parse_yes_no("yes"), True)
        self.assertIs(parse_yes_no("no"), False)

    def test_rejects_other_spellings(self) -> None:
        rejected = (
            "",
            "y",
            "n",
            "YES",
            "NO",
            "Yes",
            "No",
            " yes",
            "yes ",
            "yes\n",
            "no\t",
            "yes\u00a0",
            "\u00a0no",
            "yeah",
            "nope",
            "true",
            "false",
            "1",
            "0",
        )
        for text in rejected:
            with self.subTest(text=text):
                with self.assertRaisesRegex(YesNoError, "yes or no"):
                    parse_yes_no(text)

    def test_rejects_non_strings(self) -> None:
        for value in (None, True, False, 1, b"yes"):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    parse_yes_no(value)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
