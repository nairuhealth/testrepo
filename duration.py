"""Parse and format compact duration strings.

A duration is a sum of whole-number segments such as ``1h30m`` or
``250ms``. :func:`parse_duration` converts one to milliseconds.
:func:`format_duration` converts milliseconds back to a canonical
string that uses the largest units possible. :func:`to_timedelta`
returns the same span as a :class:`datetime.timedelta`.

Units are milliseconds (``ms``), seconds (``s``), minutes (``m``),
hours (``h``), days (``d``), and weeks (``w``). Names are
case-insensitive. Segments may appear in any order and are summed,
so ``1h1h`` is two hours. Whitespace around the text and between a
number and its unit is ignored.

The largest accepted span is 1000 years of 366 days. Inputs longer
than 128 characters are rejected.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Final

__all__ = [
    "DurationError",
    "format_duration",
    "parse_duration",
    "to_timedelta",
]


class DurationError(ValueError):
    """A duration string or millisecond count is not valid."""


_MILLISECOND: Final = 1
_SECOND: Final = 1000 * _MILLISECOND
_MINUTE: Final = 60 * _SECOND
_HOUR: Final = 60 * _MINUTE
_DAY: Final = 24 * _HOUR
_WEEK: Final = 7 * _DAY

# 1000 years of 366 days, expressed in milliseconds.
_MAX_MILLISECONDS: Final = 1000 * 366 * _DAY
_MAX_INPUT_LENGTH: Final = 128
# Reject a coefficient before converting an over-long digit run.
_MAX_COEFFICIENT_DIGITS: Final = 15

_UNITS: Final[dict[str, int]] = {
    "ms": _MILLISECOND,
    "s": _SECOND,
    "m": _MINUTE,
    "h": _HOUR,
    "d": _DAY,
    "w": _WEEK,
}

# Longest unit name first so "ms" is not read as minutes plus a leftover.
_TOKEN: Final = re.compile(
    r"(\d+)\s*(ms|s|m|h|d|w)",
    re.IGNORECASE | re.ASCII,
)

_FORMAT_UNITS: Final[tuple[tuple[str, int], ...]] = (
    ("w", _WEEK),
    ("d", _DAY),
    ("h", _HOUR),
    ("m", _MINUTE),
    ("s", _SECOND),
    ("ms", _MILLISECOND),
)


def parse_duration(value: str) -> int:
    """Return ``value`` as a non-negative number of milliseconds.

    Args:
        value: A duration such as ``"1h30m15s"`` or ``"250ms"``.

    Returns:
        The span in milliseconds. Every all-zero input returns ``0``.

    Raises:
        TypeError: ``value`` is not a string.
        DurationError: ``value`` is empty, too long, malformed, or
            larger than the supported range.
    """
    if not isinstance(value, str):
        raise TypeError(f"duration must be a string, got {type(value).__name__}")
    if len(value) > _MAX_INPUT_LENGTH:
        raise DurationError("duration exceeds the supported range")

    text = value.strip()
    if not text:
        raise DurationError("duration is empty")

    total = 0
    position = 0
    length = len(text)
    while position < length:
        while position < length and text[position].isspace():
            position += 1
        if position == length:
            break
        match = _TOKEN.match(text, position)
        if match is None:
            raise DurationError(f"invalid duration: {value!r}")
        digits = match.group(1)
        significant = digits.lstrip("0") or "0"
        if len(significant) > _MAX_COEFFICIENT_DIGITS:
            raise DurationError("duration exceeds the supported range")
        increment = int(digits) * _UNITS[match.group(2).lower()]
        if total > _MAX_MILLISECONDS - increment:
            raise DurationError("duration exceeds the supported range")
        total += increment
        position = match.end()
    return total


def format_duration(milliseconds: int) -> str:
    """Format ``milliseconds`` as a canonical duration string.

    Zero is ``"0s"``. Every larger value uses the largest fitting
    units and omits zeros, so 90 minutes is ``"1h30m"`` and exactly
    seven days is ``"1w"``.

    Args:
        milliseconds: A non-negative whole number of milliseconds.
            ``bool`` is not accepted.

    Returns:
        The canonical duration string.

    Raises:
        TypeError: ``milliseconds`` is not an ``int``.
        DurationError: ``milliseconds`` is negative or larger than
            the supported range.
    """
    if isinstance(milliseconds, bool) or not isinstance(milliseconds, int):
        raise TypeError(
            f"milliseconds must be an int, got {type(milliseconds).__name__}"
        )
    if milliseconds < 0 or milliseconds > _MAX_MILLISECONDS:
        raise DurationError("duration must be within the supported range")
    if milliseconds == 0:
        return "0s"

    parts: list[str] = []
    remaining = milliseconds
    for name, size in _FORMAT_UNITS:
        count, remaining = divmod(remaining, size)
        if count:
            parts.append(f"{count}{name}")
    return "".join(parts)


def to_timedelta(value: str) -> timedelta:
    """Return ``value`` as a :class:`datetime.timedelta`.

    Args:
        value: A duration string accepted by :func:`parse_duration`.

    Returns:
        The same span as a timedelta.

    Raises:
        TypeError: ``value`` is not a string.
        DurationError: ``value`` is not a valid duration.
    """
    return timedelta(milliseconds=parse_duration(value))
