"""Unit tests for TCP and UDP port parsing and formatting."""

from __future__ import annotations

import tracemalloc
import unittest

from port_number import PortError, format_port, parse_port


class _HugePort(str):
    """A long port string whose text conversion must not run."""

    def __len__(self) -> int:
        return 1

    def __str__(self) -> str:
        raise AssertionError("copied")


class _NameMeta(type):
    """Raises when the class name is read."""

    def __getattribute__(cls, name: str) -> object:
        if name == "__name__":
            raise RuntimeError("name was read")
        return super().__getattribute__(name)


class _NamedOdd(metaclass=_NameMeta):
    """A non-string whose type name cannot be read."""


class _ClassTrap:
    """Reading ``__class__`` is not part of the type check."""

    def __getattribute__(self, name: str) -> object:
        if name == "__class__":
            raise RuntimeError("class was read")
        return object.__getattribute__(self, name)


class _LyingPort(str):
    """Hides its real length and integer value."""

    def __len__(self) -> int:
        return 1

    def __int__(self) -> int:
        return -5


class _CountedInt(int):
    """An int subclass whose text form is not its numeric value."""

    def __str__(self) -> str:
        return "nope"

    def __format__(self, spec: str) -> str:
        return "nope"


class ParsePortTests(unittest.TestCase):
    def test_boundaries_and_widths(self) -> None:
        cases = {
            "0": 0,
            "1": 1,
            "9": 9,
            "10": 10,
            "80": 80,
            "443": 443,
            "8080": 8080,
            "65535": 65535,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                parsed = parse_port(text)
                self.assertEqual(parsed, expected)
                self.assertIs(type(parsed), int)
                self.assertEqual(format_port(parsed), text)

    def test_every_valid_port_round_trips(self) -> None:
        for port in range(65536):
            self.assertEqual(parse_port(format_port(port)), port)

    def test_rejects_non_canonical_text(self) -> None:
        rejected = (
            "",
            "00",
            "01",
            "080",
            "00000",
            "100000",
            "-1",
            "+80",
            " 80",
            "80 ",
            "80\n",
            "8 0",
            "8\u00a00",
            "\u00a080",
            "80\u00a0",
            "8\u200b0",
            "８0",
            "80a",
            "http",
            "0x50",
        )
        for text in rejected:
            with self.subTest(text=text):
                with self.assertRaises(PortError):
                    parse_port(text)

    def test_out_of_range_numerals_name_the_range(self) -> None:
        for text in ("65536", "65537", "99999"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(PortError, "0 through 65535"):
                    parse_port(text)

    def test_malformed_text_is_not_reported_as_out_of_range(self) -> None:
        for text in ("", "00", "100000", "8\u00a00", "８0"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(PortError, "invalid port"):
                    parse_port(text)

    def test_string_subclass_uses_its_real_digits(self) -> None:
        self.assertEqual(parse_port(_LyingPort("80")), 80)
        self.assertIs(type(parse_port(_LyingPort("80"))), int)
        with self.assertRaises(PortError) as caught:
            parse_port(_LyingPort("1" * 20))
        self.assertEqual(str(caught.exception), "invalid port")

    def test_overlong_subclass_is_rejected_without_copying(self) -> None:
        value = _HugePort("1" * 200_000)
        tracemalloc.start()
        tracemalloc.reset_peak()
        try:
            with self.assertRaises(PortError) as caught:
                parse_port(value)
            _current, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(str(caught.exception), "invalid port")
        self.assertLess(peak, 50_000)

    def test_type_check_does_not_read_class(self) -> None:
        with self.assertRaises(TypeError):
            parse_port(_ClassTrap())  # type: ignore[arg-type]

    def test_type_error_does_not_read_the_type_name(self) -> None:
        with self.assertRaises(TypeError):
            parse_port(_NamedOdd())  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            format_port(_NamedOdd())  # type: ignore[arg-type]

    def test_overlong_text_uses_a_fixed_message(self) -> None:
        text = "1" * 10000
        with self.assertRaises(PortError) as caught:
            parse_port(text)
        message = str(caught.exception)
        self.assertEqual(message, "invalid port")
        self.assertNotIn("1111", message)
        self.assertLessEqual(len(message), len("invalid port"))

    def test_rejects_non_strings(self) -> None:
        for value in (None, 80, b"80", 80.0):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    parse_port(value)  # type: ignore[arg-type]


class FormatPortTests(unittest.TestCase):
    def test_boundaries(self) -> None:
        self.assertEqual(format_port(0), "0")
        self.assertEqual(format_port(65535), "65535")

    def test_rejects_out_of_range_values(self) -> None:
        for port in (-1, 65536, 100000):
            with self.subTest(port=port):
                with self.assertRaisesRegex(PortError, "0 through 65535"):
                    format_port(port)

    def test_rejects_bools_and_int_subclasses(self) -> None:
        for port in (True, False, _CountedInt(80)):
            with self.subTest(port=port):
                with self.assertRaises(TypeError):
                    format_port(port)  # type: ignore[arg-type]

    def test_rejects_other_types(self) -> None:
        for port in (80.0, "80", None):
            with self.subTest(port=port):
                with self.assertRaises(TypeError):
                    format_port(port)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
