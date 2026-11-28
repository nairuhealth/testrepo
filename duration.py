"""Parse and format compact duration strings.

A duration is a sum of whole-number segments such as ``1h30m`` or
``250ms``. :func:`parse_duration` converts one to milliseconds.
:func:`format_duration` converts milliseconds back to a canonical
string that uses the largest units possible. :func:`to_timedelta`
returns the same span as a :class:`datetime.timedelta`.

Units are milliseconds (``ms``), seconds (``s``), minutes (``m``),
hours (``h``), days (``d``), and weeks (``w``). Names are ASCII and
case-insensitive. Segments may appear in any order and are summed,
so ``1h1h`` is two hours.

Whitespace may appear before the value, after the value, between
segments, and between a number and its unit. A whitespace character
is any character for which ``str.isspace()`` is true, the same set
``str.strip()`` removes. That includes ASCII whitespace and Unicode
spaces such as U+00A0 NO-BREAK SPACE. The same rule is used in every
position. Whitespace inside a number or a unit name is rejected, so
``1 0s`` and ``1m s`` are invalid. ``1 ms`` is one millisecond.

Digits are the ASCII characters ``0`` through ``9``. Fullwidth
digits, fullwidth letters, and other non-whitespace Unicode
characters are rejected.

The largest accepted span is 1000 years of 366 days. Inputs longer
than 128 characters are rejected. Length is ``len(value)`` and is
checked before whitespace is removed.
"""

from __future__ import annotations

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

_ASCII_DIGITS: Final = frozenset("0123456789")
# "ms" is one unit, so it is recognized before a lone "m".
_MILLISECOND_LEAD: Final = frozenset("mM")
_MILLISECOND_TAIL: Final = frozenset("sS")
_UNIT_LETTERS: Final = frozenset("sSmMhHdDwW")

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
            Whitespace recognized by ``str.isspace()``, including
            U+00A0 NO-BREAK SPACE, is ignored around the value,
            between segments, and between a number and its unit.

    Returns:
        The span in milliseconds. Every all-zero input returns ``0``.

    Raises:
        TypeError: ``value`` is not a string.
        DurationError: ``value`` is empty, longer than 128 characters,
            malformed, or larger than the supported range.
    """
    if not isinstance(value, str):
        raise TypeError(f"duration must be a string, got {type(value).__name__}")
    if len(value) > _MAX_INPUT_LENGTH:
        raise DurationError(
            f"duration is longer than {_MAX_INPUT_LENGTH} characters"
        )

    text = value.strip()
    if not text:
        raise DurationError("duration is empty")

    total = 0
    index = 0
    length = len(text)
    while index < length:
        index = _skip_whitespace(text, index)
        if index == length:
            break
        start = index
        while index < length and text[index] in _ASCII_DIGITS:
            index += 1
        if index == start:
            raise DurationError(f"invalid duration: {value!r}")
        digits = text[start:index]
        index = _skip_whitespace(text, index)
        unit, index = _take_unit(text, index, value)
        significant = digits.lstrip("0") or "0"
        if len(significant) > _MAX_COEFFICIENT_DIGITS:
            raise DurationError("duration exceeds the supported range")
        increment = int(digits) * _UNITS[unit]
        if total > _MAX_MILLISECONDS - increment:
            raise DurationError("duration exceeds the supported range")
        total += increment
    return total


def _skip_whitespace(text: str, index: int) -> int:
    """Advance past characters for which ``str.isspace()`` is true."""
    length = len(text)
    while index < length and text[index].isspace():
        index += 1
    return index


def _take_unit(text: str, index: int, value: str) -> tuple[str, int]:
    """Return the unit at ``index`` and the index after it.

    ``ms`` is taken before ``m`` so a millisecond is not read as a
    minute followed by a stray ``s``.
    """
    length = len(text)
    if (
        index + 1 < length
        and text[index] in _MILLISECOND_LEAD
        and text[index + 1] in _MILLISECOND_TAIL
    ):
        return "ms", index + 2
    if index < length and text[index] in _UNIT_LETTERS:
        return text[index].lower(), index + 1
    raise DurationError(f"invalid duration: {value!r}")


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
