"""Parse and compare Semantic Versioning 2.0.0 versions.

:func:`parse_version` accepts a version string with a major, minor,
and patch, an optional prerelease, and optional build metadata, for
example ``1.2.3``, ``1.2.3-alpha.1``, and ``1.0.0+20130313144700``.
The grammar is Semantic Versioning 2.0.0 and nothing else: a leading
``v``, surrounding whitespace, and PEP 440 forms such as ``1.0.0a1``
or ``1!1.0.0`` are rejected.

:func:`compare_precedence` orders versions by SemVer precedence.
Build metadata does not affect precedence. :class:`Version` equality
includes build metadata, so two versions that differ only by build
have the same precedence and are still unequal. Ordering operators
are not defined, because those two relations are different.

Numeric identifiers are unbounded non-negative integers and cannot
have a leading zero. ``0`` is valid. Parsing and formatting convert
those integers in chunks, so a number with more digits than Python's
decimal conversion limit still parses, compares, and formats. A
prerelease identifier may be a single hyphen. The hyphen that
introduces the prerelease is separate from that identifier, so
``1.0.0--`` has the identifier ``-`` and ``1.0.0-.alpha`` is invalid
because its first identifier is empty. Build identifiers keep leading
zeros, so ``1.0.0+01`` is not the same value as ``1.0.0+1``.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Final

__all__ = [
    "Version",
    "VersionError",
    "compare_precedence",
    "parse_version",
]


class VersionError(ValueError):
    """A version string or component is not valid SemVer."""


_DIGITS: Final = frozenset("0123456789")
_LETTERS: Final = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")
_IDENT_CHARS: Final = _DIGITS | _LETTERS | frozenset("-")
_NONDIGITS: Final = _LETTERS | frozenset("-")


@dataclass(frozen=True, slots=True, order=False)
class Version:
    """One Semantic Versioning 2.0.0 version.

    ``prerelease`` is empty for a normal version. Numeric prerelease
    identifiers are ``int`` values. Identifiers that contain a letter
    or hyphen are ``str`` values. ``build`` identifiers are always
    strings, so leading zeros are preserved.

    The constructor accepts a tuple or a list for ``prerelease`` and
    ``build``. Both attributes are stored as tuples. A numeric
    prerelease identifier written as a string, such as ``"1"``, is
    stored as an ``int``.

    ``str`` and ``repr`` format every integer with the chunked decimal
    conversion, including a major, minor, patch, or numeric prerelease
    identifier that is longer than Python's decimal digit limit.

    Attributes:
        major: Non-negative major number.
        minor: Non-negative minor number.
        patch: Non-negative patch number.
        prerelease: Prerelease identifiers. Empty for a normal version.
        build: Build identifiers. Empty when the version has no build.
    """

    major: int
    minor: int
    patch: int
    prerelease: tuple[int | str, ...] = ()
    build: tuple[str, ...] = ()

    def __init__(
        self,
        major: int,
        minor: int,
        patch: int,
        prerelease: tuple[int | str, ...] | list[int | str] | list[str] | list[int] = (),
        build: tuple[str, ...] | list[str] = (),
    ) -> None:
        checked_major = _require_count(major, "major")
        checked_minor = _require_count(minor, "minor")
        checked_patch = _require_count(patch, "patch")
        checked_prerelease = tuple(
            _normalize_prerelease_item(item)
            for item in _as_sequence(prerelease, "prerelease")
        )
        checked_build = tuple(
            _normalize_build_item(item) for item in _as_sequence(build, "build")
        )
        object.__setattr__(self, "major", checked_major)
        object.__setattr__(self, "minor", checked_minor)
        object.__setattr__(self, "patch", checked_patch)
        object.__setattr__(self, "prerelease", checked_prerelease)
        object.__setattr__(self, "build", checked_build)

    def __repr__(self) -> str:
        """Return a constructor-style representation.

        Integers are rendered with :func:`_decimal_from_int` so a long
        numeric identifier does not raise ``ValueError`` from
        ``repr(version)``, ``%r``, or an assertion diff.
        """
        return (
            "Version("
            f"major={_decimal_from_int(self.major)}, "
            f"minor={_decimal_from_int(self.minor)}, "
            f"patch={_decimal_from_int(self.patch)}, "
            f"prerelease={_format_sequence(self.prerelease)}, "
            f"build={_format_sequence(self.build)})"
        )

    def __str__(self) -> str:
        """Return the canonical SemVer text for this version."""
        text = ".".join(
            _decimal_from_int(part) for part in (self.major, self.minor, self.patch)
        )
        if self.prerelease:
            rendered = [
                _decimal_from_int(part) if isinstance(part, int) else part
                for part in self.prerelease
            ]
            text += "-" + ".".join(rendered)
        if self.build:
            text += "+" + ".".join(self.build)
        return text


def parse_version(value: str) -> Version:
    """Return the SemVer version described by ``value``.

    Args:
        value: An exact Semantic Versioning 2.0.0 string. Leading and
            trailing whitespace is not ignored.

    Returns:
        The parsed version. Its text form is canonical, so a numeric
        identifier has no leading zero and build text is unchanged.

    Raises:
        TypeError: ``value`` is not a string.
        VersionError: ``value`` is empty or is not valid SemVer.
    """
    if not isinstance(value, str):
        raise TypeError(f"version must be a string, got {type(value).__name__}")
    if value == "":
        raise VersionError("version is empty")

    index = 0
    major, index = _read_numeric_text(value, index)
    index = _require_dot(value, index)
    minor, index = _read_numeric_text(value, index)
    index = _require_dot(value, index)
    patch, index = _read_numeric_text(value, index)

    prerelease_text: tuple[str, ...] = ()
    build: tuple[str, ...] = ()
    if index < len(value) and value[index] == "-":
        index += 1
        prerelease_text, index = _read_prerelease_text(value, index)
    if index < len(value) and value[index] == "+":
        index += 1
        build, index = _read_build(value, index)
    if index != len(value):
        raise _invalid(value)
    # The grammar is valid. Numeric conversion happens only now, so a
    # long digit run followed by an invalid character is rejected first.
    return Version(
        _int_from_decimal(major),
        _int_from_decimal(minor),
        _int_from_decimal(patch),
        tuple(_prerelease_value(token) for token in prerelease_text),
        build,
    )


def compare_precedence(left: Version, right: Version) -> int:
    """Compare ``left`` and ``right`` by SemVer precedence.

    Major, minor, and patch are compared numerically. A prerelease
    version precedes the normal version with the same core. Prerelease
    identifiers are then compared from left to right: numeric
    identifiers numerically, alphanumeric identifiers by ASCII code
    point, and any numeric identifier before any alphanumeric one.
    If one prerelease sequence is a prefix of the other, the shorter
    one precedes. Build metadata is ignored.

    Args:
        left: A :class:`Version`.
        right: A :class:`Version`.

    Returns:
        ``-1`` when ``left`` precedes ``right``, ``1`` when ``right``
        precedes ``left``, and ``0`` when neither precedes the other.

    Raises:
        TypeError: Either argument is not a :class:`Version`.
    """
    if not isinstance(left, Version) or not isinstance(right, Version):
        raise TypeError("precedence can only compare Version values")
    left_key = _precedence_key(left)
    right_key = _precedence_key(right)
    if left_key < right_key:
        return -1
    if left_key > right_key:
        return 1
    return 0


def _precedence_key(version: Version) -> tuple[object, ...]:
    """Return a tuple ordered by SemVer precedence.

    A normal version ranks after every prerelease with the same core.
    Numeric prerelease identifiers rank before alphanumeric ones.
    Python compares a shorter tuple as smaller when it is a prefix, which
    matches the SemVer rule for a longer prerelease sequence.
    """
    identifiers = tuple(
        (0, part) if isinstance(part, int) else (1, part) for part in version.prerelease
    )
    # 0 sorts a prerelease before 1, the normal version with the same core.
    release_rank = 0 if version.prerelease else 1
    return (version.major, version.minor, version.patch, release_rank, identifiers)


def _require_count(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{label} must be an int, got {type(value).__name__}")
    if value < 0:
        raise VersionError(f"{label} must be non-negative")
    return value


def _as_sequence(value: object, label: str) -> tuple[object, ...]:
    if isinstance(value, tuple):
        return value
    if isinstance(value, list):
        return tuple(value)
    raise TypeError(f"{label} must be a tuple or list, got {type(value).__name__}")


def _normalize_prerelease_item(item: object) -> int | str:
    if isinstance(item, bool) or not isinstance(item, (int, str)):
        raise TypeError(
            "prerelease identifier must be an int or str, "
            f"got {type(item).__name__}"
        )
    if isinstance(item, int):
        if item < 0:
            raise VersionError("prerelease number must be non-negative")
        return item
    if _is_numeric_identifier(item):
        return _int_from_decimal(item)
    if _is_alphanumeric_identifier(item):
        return item
    raise VersionError(f"invalid prerelease identifier: {item!r}")


def _normalize_build_item(item: object) -> str:
    if isinstance(item, bool) or not isinstance(item, str):
        raise TypeError(f"build identifier must be a str, got {type(item).__name__}")
    if not _is_build_identifier(item):
        raise VersionError(f"invalid build identifier: {item!r}")
    return item


def _is_numeric_identifier(token: str) -> bool:
    """Return True for ``0`` or a digit string with no leading zero."""
    if not token or any(char not in _DIGITS for char in token):
        return False
    return token == "0" or token[0] != "0"


def _is_alphanumeric_identifier(token: str) -> bool:
    """Return True for a non-empty ASCII identifier that is not numeric."""
    if not token or any(char not in _IDENT_CHARS for char in token):
        return False
    return any(char in _NONDIGITS for char in token)


def _is_build_identifier(token: str) -> bool:
    return bool(token) and all(char in _IDENT_CHARS for char in token)


def _format_sequence(items: tuple[int | str, ...] | tuple[str, ...]) -> str:
    """Return a tuple literal that does not convert long integers at once."""
    if not items:
        return "()"
    rendered = [
        _decimal_from_int(item) if isinstance(item, int) else repr(item) for item in items
    ]
    if len(rendered) == 1:
        return f"({rendered[0]},)"
    return f"({', '.join(rendered)})"


def _invalid(value: str) -> VersionError:
    return VersionError(f"invalid version: {value!r}")


def _int_from_decimal(digits: str) -> int:
    """Return the integer value of a string of ASCII digits.

    ``digits`` has no leading zero unless it is ``"0"``. A value inside
    the interpreter's decimal limit uses ``int``. A longer value is
    converted in smaller chunks so parsing does not raise ``ValueError``
    or change that limit.
    """
    if digits == "0":
        return 0
    limit = sys.get_int_max_str_digits()
    if limit == 0 or len(digits) <= limit:
        return int(digits)
    value = 0
    chunk = max(1, limit - 1)
    for start in range(0, len(digits), chunk):
        part = digits[start : start + chunk]
        value = value * (10 ** len(part)) + int(part)
    return value


def _decimal_from_int(value: int) -> str:
    """Return the decimal digits of a non-negative integer.

    Values inside the interpreter's decimal limit use ``str``. Longer
    values are formatted in chunks, so ``str(version)`` and
    ``repr(version)`` do not raise ``ValueError`` for a long major,
    minor, patch, or numeric prerelease identifier.
    """
    if value < 0:
        raise VersionError("version number must be non-negative")
    if value == 0:
        return "0"
    if _builtin_decimal_fits(value):
        try:
            return str(value)
        except ValueError:
            pass
    return _decimal_from_int_chunks(value)


def _builtin_decimal_fits(value: int) -> bool:
    """Return True when ``str(value)`` should be within the digit limit.

    ``log10(2)`` is less than 30103/100000, so the estimate is not
    smaller than the real number of digits. A small integer therefore
    uses builtin formatting instead of a multi-thousand-digit divisor.
    """
    limit = sys.get_int_max_str_digits()
    if limit == 0:
        return True
    estimated = (value.bit_length() * 30103) // 100000 + 1
    return estimated <= limit


def _decimal_from_int_chunks(value: int) -> str:
    limit = sys.get_int_max_str_digits()
    chunk = 4000 if limit == 0 else max(1, limit - 1)
    base = 10 ** chunk
    parts: list[str] = []
    while value:
        value, remainder = divmod(value, base)
        text = str(remainder)
        if value:
            text = text.zfill(chunk)
        parts.append(text)
    return "".join(reversed(parts))


def _read_numeric_text(text: str, index: int) -> tuple[str, int]:
    """Return the next numeric identifier without converting it."""
    if index >= len(text) or text[index] not in _DIGITS:
        raise _invalid(text)
    if text[index] == "0":
        return "0", index + 1
    start = index
    length = len(text)
    while index < length and text[index] in _DIGITS:
        index += 1
    return text[start:index], index


def _require_dot(text: str, index: int) -> int:
    if index >= len(text) or text[index] != ".":
        raise _invalid(text)
    return index + 1


def _read_identifier(text: str, index: int) -> tuple[str, int]:
    start = index
    length = len(text)
    while index < length and text[index] in _IDENT_CHARS:
        index += 1
    if index == start:
        raise _invalid(text)
    return text[start:index], index


def _read_prerelease_text(text: str, index: int) -> tuple[tuple[str, ...], int]:
    """Return prerelease identifier text without converting numbers."""
    items: list[str] = []
    token, index = _read_identifier(text, index)
    _require_prerelease_token(token, text)
    items.append(token)
    while index < len(text) and text[index] == ".":
        index += 1
        token, index = _read_identifier(text, index)
        _require_prerelease_token(token, text)
        items.append(token)
    return tuple(items), index


def _read_build(text: str, index: int) -> tuple[tuple[str, ...], int]:
    items: list[str] = []
    token, index = _read_identifier(text, index)
    items.append(token)
    while index < len(text) and text[index] == ".":
        index += 1
        token, index = _read_identifier(text, index)
        items.append(token)
    return tuple(items), index


def _require_prerelease_token(token: str, original: str) -> None:
    if _is_numeric_identifier(token) or _is_alphanumeric_identifier(token):
        return
    raise _invalid(original)


def _prerelease_value(token: str) -> int | str:
    if _is_numeric_identifier(token):
        return _int_from_decimal(token)
    return token
