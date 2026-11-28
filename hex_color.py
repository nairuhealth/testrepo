"""Parse and format ``#RRGGBB`` colors.

:func:`parse_hex_color` accepts exactly seven characters: ``#`` and
six ASCII hexadecimal digits. The digits are ``0`` through ``9``,
``a`` through ``f``, and ``A`` through ``F``. The length is read
from the string data, not from a custom ``__len__``. A ``str``
subclass is copied to a plain ``str`` only when that length is seven
characters or fewer, so a custom length or indexing method cannot
hide characters. Nothing is stripped or ignored, so a space, a
non-breaking space, or a short form such as ``#RGB`` is rejected.
Longer text raises ``ColorError`` with the message ``invalid color``
and is not copied into the error.
The result is three plain ``int`` values in red, green, blue order,
each from 0 through 255.

:func:`format_hex_color` accepts three plain ``int`` values in that
range and returns the lowercase text ``#rrggbb``. ``bool`` and every
other ``int`` subclass are rejected, so formatting uses a real
``int``.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ColorError",
    "format_hex_color",
    "parse_hex_color",
]

_HEX: Final = frozenset("0123456789abcdefABCDEF")


class ColorError(ValueError):
    """A color string or channel value is not valid."""


def parse_hex_color(value: str) -> tuple[int, int, int]:
    """Return the red, green, and blue channels of ``value``.

    Args:
        value: A string of the form ``#RRGGBB``. Letter case does not
            matter. The string must be exactly those seven characters.

    Returns:
        Three plain integers from 0 through 255.

    Raises:
        TypeError: ``value`` is not a string.
        ColorError: ``value`` is not a ``#RRGGBB`` color.
    """
    if not issubclass(type(value), str):
        raise TypeError("color must be a string")
    if str.__len__(value) > 7:
        raise ColorError("invalid color")
    text = _plain_text(value)
    if len(text) != 7 or text[0] != "#" or any(char not in _HEX for char in text[1:]):
        raise ColorError(f"invalid color: {text!r}")
    return (
        int(text[1:3], 16),
        int(text[3:5], 16),
        int(text[5:7], 16),
    )


def format_hex_color(red: int, green: int, blue: int) -> str:
    """Return ``red``, ``green``, and ``blue`` as ``#rrggbb``.

    Args:
        red: A plain ``int`` from 0 through 255.
        green: A plain ``int`` from 0 through 255.
        blue: A plain ``int`` from 0 through 255.

    Returns:
        Seven characters, ``#`` plus six lowercase hexadecimal digits.

    Raises:
        TypeError: A channel is not a plain ``int``.
        ColorError: A channel is outside 0 through 255.
    """
    channels = (
        _channel(red, "red"),
        _channel(green, "green"),
        _channel(blue, "blue"),
    )
    return "#" + "".join(f"{channel:02x}" for channel in channels)


def _plain_text(value: str) -> str:
    """Return the stored characters of ``value`` as a plain ``str``."""
    if type(value) is str:
        return value
    return str.__str__(value)


def _channel(value: object, label: str) -> int:
    if type(value) is not int:
        raise TypeError(f"{label} must be an int")
    if value < 0 or value > 255:
        raise ColorError(f"{label} must be from 0 through 255")
    return value
