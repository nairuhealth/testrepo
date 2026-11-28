"""Parse and format TCP and UDP port numbers.

A port is an integer from 0 through 65535. :func:`parse_port` accepts
the canonical decimal text of one of those integers: ``0``, or one to
five ASCII digits that do not start with ``0``. The length is read
from the string data, not from a custom ``__len__``. A ``str``
subclass is copied to a plain ``str`` only when that length is at
most five characters, so a custom integer conversion cannot change
the result. Nothing is stripped or ignored. Longer text raises
``PortError`` with the message ``invalid port`` and is not copied
into the error.
:func:`format_port` writes that same text from a plain ``int``.
``bool`` and every other ``int`` subclass are rejected.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "PortError",
    "format_port",
    "parse_port",
]

_DIGITS: Final = frozenset("0123456789")
_MAX_PORT: Final = 65535


class PortError(ValueError):
    """A port string or integer is not valid."""


def parse_port(value: str) -> int:
    """Return the port described by ``value``.

    Args:
        value: ``"0"`` or a decimal numeral from ``"1"`` through
            ``"65535"`` with no leading zero. The text is not trimmed.

    Returns:
        A plain ``int`` from 0 through 65535.

    Raises:
        TypeError: ``value`` is not a string.
        PortError: ``value`` is not canonical decimal text, or its
            value is greater than 65535.
    """
    if not issubclass(type(value), str):
        raise TypeError("port must be a string")
    if str.__len__(value) > 5:
        raise PortError("invalid port")
    text = _plain_text(value)
    if (
        not text
        or any(char not in _DIGITS for char in text)
        or (len(text) > 1 and text[0] == "0")
    ):
        raise PortError(f"invalid port: {text!r}")
    number = int(text)
    if number > _MAX_PORT:
        raise PortError("port must be from 0 through 65535")
    return number


def _plain_text(value: str) -> str:
    """Return the stored characters of ``value`` as a plain ``str``."""
    if type(value) is str:
        return value
    return str.__str__(value)


def format_port(port: int) -> str:
    """Return the canonical decimal text of ``port``.

    Args:
        port: A plain ``int`` from 0 through 65535.

    Returns:
        ``"0"`` or the decimal digits with no leading zero.

    Raises:
        TypeError: ``port`` is not a plain ``int``.
        PortError: ``port`` is outside 0 through 65535.
    """
    if type(port) is not int:
        raise TypeError("port must be an int")
    if port < 0 or port > _MAX_PORT:
        raise PortError("port must be from 0 through 65535")
    return str(port)
