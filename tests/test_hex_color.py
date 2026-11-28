"""Unit tests for #RRGGBB color parsing and formatting."""

from __future__ import annotations

import tracemalloc
import unittest

from hex_color import ColorError, format_hex_color, parse_hex_color


class _HugeColor(str):
    """A long color string whose text conversion must not run."""

    def __len__(self) -> int:
        return 7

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


class _LongColor(str):
    """Reports length 7 while holding eight real characters."""

    def __len__(self) -> int:
        return 7

    def __getitem__(self, item: object) -> str:
        shown = "#123456"
        if isinstance(item, slice):
            return shown[item]
        return shown[item]  # type: ignore[index]


class _CountedInt(int):
    """An int subclass whose text form is not its numeric value."""

    def __str__(self) -> str:
        return "nope"

    def __format__(self, spec: str) -> str:
        return "nope"


class ParseHexColorTests(unittest.TestCase):
    def test_lowercase_and_uppercase_digits(self) -> None:
        self.assertEqual(parse_hex_color("#000000"), (0, 0, 0))
        self.assertEqual(parse_hex_color("#ffffff"), (255, 255, 255))
        self.assertEqual(parse_hex_color("#FFFFFF"), (255, 255, 255))
        self.assertEqual(parse_hex_color("#0a1B2c"), (10, 27, 44))
        for channel in parse_hex_color("#0a1B2c"):
            self.assertIs(type(channel), int)

    def test_each_channel_round_trips(self) -> None:
        for value in range(256):
            for channels in ((value, 0, 0), (0, value, 0), (0, 0, value)):
                text = format_hex_color(*channels)
                with self.subTest(channels=channels):
                    self.assertEqual(parse_hex_color(text), channels)
                    self.assertEqual(parse_hex_color(text.upper()), channels)
                    self.assertEqual(text, "#" + "".join(f"{part:02x}" for part in channels))

    def test_rejects_other_spellings(self) -> None:
        rejected = (
            "",
            "#",
            "#fff",
            "#ffff",
            "#fffffff",
            "#ffffffff",
            "ffffff",
            "#gg0000",
            "#00gg00",
            "#0000gg",
            "#00GG00",
            " #ffffff",
            "#ffffff ",
            "#ffff ff",
            "#fff\nfff",
            "#\u00a0ffffff",
            "#ffffff\u00a0",
            "#ff\u200b0000",
            "#１２3456",
            "#0a1b2g",
            "rgb(0, 0, 0)",
            "#RGB",
        )
        for text in rejected:
            with self.subTest(text=text):
                with self.assertRaises(ColorError):
                    parse_hex_color(text)

    def test_string_subclass_cannot_hide_an_extra_character(self) -> None:
        with self.assertRaises(ColorError):
            parse_hex_color(_LongColor("#1234567"))
        self.assertEqual(parse_hex_color(_LongColor("#123456")), (0x12, 0x34, 0x56))

    def test_overlong_subclass_is_rejected_without_copying(self) -> None:
        value = _HugeColor("#" + "1" * 200_000)
        tracemalloc.start()
        tracemalloc.reset_peak()
        try:
            with self.assertRaises(ColorError) as caught:
                parse_hex_color(value)
            _current, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertEqual(str(caught.exception), "invalid color")
        self.assertLess(peak, 50_000)

    def test_type_check_does_not_read_class(self) -> None:
        with self.assertRaises(TypeError):
            parse_hex_color(_ClassTrap())  # type: ignore[arg-type]

    def test_type_error_does_not_read_the_type_name(self) -> None:
        with self.assertRaises(TypeError):
            parse_hex_color(_NamedOdd())  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            format_hex_color(_NamedOdd(), 0, 0)  # type: ignore[arg-type]

    def test_overlong_text_is_rejected_without_echoing_it(self) -> None:
        text = "#" + "1" * 10000
        with self.assertRaises(ColorError) as caught:
            parse_hex_color(text)
        message = str(caught.exception)
        self.assertEqual(message, "invalid color")
        self.assertNotIn("1111", message)

    def test_rejects_non_strings(self) -> None:
        for value in (None, 0xFFFFFF, b"#ffffff", 1.0):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    parse_hex_color(value)  # type: ignore[arg-type]


class FormatHexColorTests(unittest.TestCase):
    def test_boundaries(self) -> None:
        self.assertEqual(format_hex_color(0, 0, 0), "#000000")
        self.assertEqual(format_hex_color(255, 255, 255), "#ffffff")
        self.assertEqual(format_hex_color(10, 11, 12), "#0a0b0c")

    def test_rejects_out_of_range_channels(self) -> None:
        for args in ((-1, 0, 0), (0, -1, 0), (0, 0, -1), (256, 0, 0), (0, 256, 0), (0, 0, 256)):
            with self.subTest(args=args):
                with self.assertRaisesRegex(ColorError, "0 through 255"):
                    format_hex_color(*args)

    def test_rejects_bools_and_int_subclasses(self) -> None:
        for args in ((True, 0, 0), (0, False, 0), (0, 0, True), (_CountedInt(1), 0, 0)):
            with self.subTest(args=args):
                with self.assertRaises(TypeError):
                    format_hex_color(*args)  # type: ignore[arg-type]

    def test_rejects_other_channel_types(self) -> None:
        for args in ((1.0, 0, 0), ("0", 0, 0), (None, 0, 0)):
            with self.subTest(args=args):
                with self.assertRaises(TypeError):
                    format_hex_color(*args)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
