"""Parse the words ``yes`` and ``no``.

:func:`parse_yes_no` accepts exactly those two lowercase strings.
It does not trim the text, ignore case, or accept abbreviations.
"""

from __future__ import annotations

__all__ = [
    "YesNoError",
    "parse_yes_no",
]


class YesNoError(ValueError):
    """The text is not exactly ``yes`` or ``no``."""


def parse_yes_no(value: str) -> bool:
    """Return ``True`` for ``yes`` and ``False`` for ``no``.

    Args:
        value: The exact string ``yes`` or ``no``.

    Returns:
        ``True`` when ``value`` is ``yes``, otherwise ``False``.

    Raises:
        TypeError: ``value`` is not a string.
        YesNoError: ``value`` is any other string.
    """
    if not isinstance(value, str):
        raise TypeError("answer must be a string")
    if value == "yes":
        return True
    if value == "no":
        return False
    raise YesNoError("answer must be yes or no")
