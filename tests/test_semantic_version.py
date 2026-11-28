"""Unit tests for Semantic Versioning 2.0.0 parsing and precedence."""

from __future__ import annotations

import sys
import time
import unittest

from semantic_version import Version, VersionError, compare_precedence, parse_version


class ParseVersionTests(unittest.TestCase):
    def test_accepts_spec_examples(self) -> None:
        cases = (
            ("0.0.0", Version(0, 0, 0)),
            ("1.2.3", Version(1, 2, 3)),
            ("1.0.0-alpha", Version(1, 0, 0, ("alpha",))),
            ("1.0.0-alpha.1", Version(1, 0, 0, ("alpha", 1))),
            ("1.0.0-0.3.7", Version(1, 0, 0, (0, 3, 7))),
            ("1.0.0-x.7.z.92", Version(1, 0, 0, ("x", 7, "z", 92))),
            ("1.0.0-alpha+001", Version(1, 0, 0, ("alpha",), ("001",))),
            (
                "1.0.0+20130313144700",
                Version(1, 0, 0, (), ("20130313144700",)),
            ),
            (
                "1.0.0-beta+exp.sha.5114f85",
                Version(1, 0, 0, ("beta",), ("exp", "sha", "5114f85")),
            ),
            (
                "1.0.0+21AF26D3----117B344092BD",
                Version(1, 0, 0, (), ("21AF26D3----117B344092BD",)),
            ),
            ("1.0.0--", Version(1, 0, 0, ("-",))),
            ("1.0.0--.alpha", Version(1, 0, 0, ("-", "alpha"))),
            ("1.0.0--alpha", Version(1, 0, 0, ("-alpha",))),
            ("1.0.0+-", Version(1, 0, 0, (), ("-",))),
            ("1.0.0--+build", Version(1, 0, 0, ("-",), ("build",))),
            ("1.0.0-0a", Version(1, 0, 0, ("0a",))),
            ("1.0.0-alpha-1", Version(1, 0, 0, ("alpha-1",))),
            ("1.0.0+build-1", Version(1, 0, 0, (), ("build-1",))),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                parsed = parse_version(text)
                self.assertEqual(parsed, expected)
                self.assertEqual(str(parsed), text)
                self.assertEqual(parse_version(str(parsed)), parsed)

    def test_numbers_longer_than_the_builtin_decimal_limit(self) -> None:
        limit = sys.get_int_max_str_digits()
        width = 5000 if limit == 0 else limit + 1
        smaller = "1" + "0" * (width - 1)
        larger = "9" * width
        if limit != 0:
            with self.assertRaises(ValueError):
                int(larger)

        low = parse_version(f"{smaller}.0.0")
        high = parse_version(f"{larger}.0.0")
        self.assertEqual(str(low), f"{smaller}.0.0")
        self.assertEqual(str(high), f"{larger}.0.0")
        self.assertEqual(compare_precedence(low, high), -1)
        self.assertEqual(str(Version(high.major, 0, 0)), f"{larger}.0.0")

        pre_low = parse_version(f"1.0.0-{smaller}")
        pre_high = parse_version(f"1.0.0-{larger}")
        self.assertEqual(pre_low.prerelease, (low.major,))
        self.assertEqual(pre_high.prerelease, (high.major,))
        self.assertEqual(str(pre_high), f"1.0.0-{larger}")
        self.assertEqual(compare_precedence(pre_low, pre_high), -1)
        self.assertEqual(
            str(Version(1, 0, 0, prerelease=(high.major,))),
            f"1.0.0-{larger}",
        )
        self.assertEqual(
            compare_precedence(pre_high, parse_version("1.0.0")),
            -1,
        )
        self.assertIn(f"major={larger}", repr(high))
        self.assertIn(f"prerelease=({larger},)", repr(pre_high))
        wide = parse_version(f"1.{larger}.{smaller}")
        self.assertEqual(str(wide), f"1.{larger}.{smaller}")
        self.assertIn(f"minor={larger}", repr(wide))
        self.assertIn(f"patch={smaller}", repr(wide))
        self.assertIn(larger, "%r" % (high,))
        self.assertIn(larger, "%r" % (pre_high,))

    def test_invalid_long_numeric_text_is_rejected_without_conversion(self) -> None:
        limit = sys.get_int_max_str_digits()
        width = 20000 if limit == 0 else limit + 5000
        digits = "9" * width
        samples = (
            digits,
            digits + "x",
            f"1.2.{digits}!",
            f"1.0.0-{digits}!",
        )
        started = time.perf_counter()
        for text in samples:
            with self.subTest(text=text[:12]):
                with self.assertRaises(VersionError):
                    parse_version(text)
        self.assertLess(time.perf_counter() - started, 1.0)

    def test_small_versions_use_ordinary_decimal_text(self) -> None:
        version = Version(1, 2, 3)
        self.assertEqual(str(version), "1.2.3")
        self.assertEqual(
            repr(version),
            "Version(major=1, minor=2, patch=3, prerelease=(), build=())",
        )

    def test_a_long_leading_zero_is_invalid_not_a_conversion_error(self) -> None:
        limit = sys.get_int_max_str_digits()
        width = 5000 if limit == 0 else limit + 1
        text = "0" + "1" * (width - 1) + ".0.0"
        with self.assertRaises(VersionError):
            parse_version(text)
        with self.assertRaises(VersionError):
            parse_version("1.0.0-" + "0" + "1" * (width - 1))

    def test_numeric_core_is_not_truncated(self) -> None:
        major = "9" * 40
        text = f"{major}.1.2"
        parsed = parse_version(text)
        self.assertEqual(parsed.major, int(major))
        self.assertEqual(parsed.minor, 1)
        self.assertEqual(parsed.patch, 2)
        self.assertEqual(str(parsed), text)

    def test_build_preserves_case_and_leading_zeros(self) -> None:
        parsed = parse_version("1.2.3+SHA.01")
        self.assertEqual(parsed.build, ("SHA", "01"))
        self.assertEqual(str(parsed), "1.2.3+SHA.01")
        self.assertNotEqual(parsed, parse_version("1.2.3+sha.01"))
        self.assertNotEqual(parsed, parse_version("1.2.3+SHA.1"))

    def test_repr_matches_the_constructor_form(self) -> None:
        version = parse_version("1.2.3-alpha.1+build.01")
        self.assertEqual(
            repr(version),
            "Version(major=1, minor=2, patch=3, "
            "prerelease=('alpha', 1), build=('build', '01'))",
        )
        self.assertEqual(repr(parse_version("1.0.0--")), "Version(major=1, minor=0, patch=0, prerelease=('-',), build=())")

    def test_string_prerelease_number_is_stored_as_int(self) -> None:
        version = Version(1, 0, 0, prerelease=["alpha", "1", "0"])
        self.assertEqual(version.prerelease, ("alpha", 1, 0))
        self.assertEqual(str(version), "1.0.0-alpha.1.0")

    def test_constructor_copies_lists(self) -> None:
        prerelease = ["alpha", "1"]
        build = ["build", "01"]
        version = Version(1, 0, 0, prerelease=prerelease, build=build)
        prerelease.append("later")
        build.append("later")
        self.assertEqual(version.prerelease, ("alpha", 1))
        self.assertEqual(version.build, ("build", "01"))
        self.assertIsInstance(version.prerelease, tuple)
        self.assertIsInstance(version.build, tuple)

    def test_rejects_empty_partial_and_non_semver_text(self) -> None:
        rejected = (
            "   ",
            "\n1.0.0",
            "1.0.0\n",
            "1.0.0 ",
            "\u00a01.0.0",
            "1.0.0\u00a0",
            "v1.0.0",
            "V1.2.3",
            "1",
            "1.0",
            "1.0.0.0",
            "01.0.0",
            "1.01.0",
            "1.0.01",
            "1.0.0-01",
            "1.0.0-",
            "1.0.0+",
            "1.0.0-.alpha",
            "1.0.0-+",
            "1.0.0-+build",
            "1.0.0-+ ",
            "1.0.0-alpha.",
            "1.0.0+build.",
            "1.0.0-alpha..1",
            "1.0.0+..",
            "+1.0.0",
            "-1.0.0",
            "1.0.0-al pha",
            "1.0.0-alpha_1",
            "1.0.0a1",
            "1.0.0.dev1",
            "1!1.0.0",
            "*",
            "1.x.0",
            "１.0.0",
            "1.0.0-α",
            "1.0.0-alpha\u200b",
            "1.0.0\u2010alpha",  # U+2010 hyphen, not ASCII "-"
        )
        for text in rejected:
            with self.subTest(text=text):
                with self.assertRaises(VersionError):
                    parse_version(text)

    def test_empty_string_is_distinct_from_malformed_text(self) -> None:
        with self.assertRaisesRegex(VersionError, "empty"):
            parse_version("")
        with self.assertRaisesRegex(VersionError, "invalid"):
            parse_version("1.0")

    def test_rejects_non_strings(self) -> None:
        for value in (None, 1, b"1.0.0", 1.0):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    parse_version(value)  # type: ignore[arg-type]


class VersionConstructorTests(unittest.TestCase):
    def test_rejects_booleans_and_negative_counts(self) -> None:
        with self.assertRaises(TypeError):
            Version(True, 0, 0)
        with self.assertRaises(TypeError):
            Version(0, False, 0)
        with self.assertRaises(TypeError):
            Version(0, 0, True)
        for args in ((-1, 0, 0), (0, -1, 0), (0, 0, -1)):
            with self.subTest(args=args):
                with self.assertRaises(VersionError):
                    Version(*args)

    def test_rejects_bad_prerelease_and_build_identifiers(self) -> None:
        invalid = (
            {"prerelease": ("01",)},
            {"prerelease": ("",)},
            {"prerelease": ("a.b",)},
            {"prerelease": ("α",)},
            {"prerelease": (-1,)},
            {"prerelease": (True,)},
            {"prerelease": "alpha"},
            {"build": ("",)},
            {"build": ("a.b",)},
            {"build": (1,)},
            {"build": (True,)},
            {"build": "build"},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises((TypeError, VersionError)):
                    Version(1, 0, 0, **kwargs)

    def test_negative_prerelease_number_names_the_problem(self) -> None:
        with self.assertRaisesRegex(VersionError, "non-negative"):
            Version(1, 0, 0, prerelease=(-1,))
        with self.assertRaises(TypeError):
            Version(1, 0, 0, prerelease=(True,))


class PrecedenceTests(unittest.TestCase):
    def test_spec_order(self) -> None:
        ordered = (
            "1.0.0-alpha",
            "1.0.0-alpha.1",
            "1.0.0-alpha.beta",
            "1.0.0-beta",
            "1.0.0-beta.2",
            "1.0.0-beta.11",
            "1.0.0-rc.1",
            "1.0.0",
        )
        self._assert_total_order(ordered)

    def test_core_numbers_compare_numerically(self) -> None:
        self._assert_total_order(
            (
                "1.0.0-rc.1",
                "1.0.0",
                "1.0.1",
                "1.0.9",
                "1.0.10",
                "1.1.0",
                "1.9.9",
                "2.0.0-0",
                "2.0.0",
                "10.0.0",
            )
        )

    def test_numeric_identifiers_precede_alphanumeric_ones(self) -> None:
        self._assert_total_order(("1.0.0-1", "1.0.0--", "1.0.0-0a", "1.0.0-a"))
        self.assertEqual(
            compare_precedence(parse_version("1.0.0-0"), parse_version("1.0.0-0a")),
            -1,
        )

    def test_ascii_sort_order_is_case_sensitive(self) -> None:
        self._assert_total_order(
            ("1.0.0-A", "1.0.0-Z", "1.0.0-a", "1.0.0-alpha", "1.0.0-z")
        )

    def test_build_metadata_does_not_change_precedence(self) -> None:
        left = parse_version("1.0.0-alpha+001")
        right = parse_version("1.0.0-alpha+002")
        plain = parse_version("1.0.0-alpha")
        other_build = parse_version("1.0.0+zzz")
        plain_release = parse_version("1.0.0")
        self.assertEqual(compare_precedence(left, right), 0)
        self.assertEqual(compare_precedence(left, plain), 0)
        self.assertEqual(compare_precedence(other_build, plain_release), 0)
        self.assertNotEqual(left, right)
        self.assertNotEqual(left, plain)
        self.assertNotEqual(other_build, plain_release)
        self.assertEqual(left, parse_version("1.0.0-alpha+001"))

    def test_result_is_a_sign_not_a_distance(self) -> None:
        self.assertEqual(
            compare_precedence(parse_version("3.0.0"), parse_version("1.0.0")),
            1,
        )
        self.assertEqual(
            compare_precedence(parse_version("1.0.0"), parse_version("3.0.0")),
            -1,
        )

    def test_same_object_has_equal_precedence(self) -> None:
        version = parse_version("1.2.3-rc.1+build")
        self.assertEqual(compare_precedence(version, version), 0)

    def test_rejects_non_versions(self) -> None:
        version = parse_version("1.2.3")
        for args in (("1.2.3", version), (version, "1.2.3"), (None, None)):
            with self.subTest(args=args):
                with self.assertRaises(TypeError):
                    compare_precedence(args[0], args[1])  # type: ignore[arg-type]

    def test_equal_versions_are_interchangeable_as_dict_keys(self) -> None:
        versions = {
            parse_version("1.0.0+a"),
            parse_version("1.0.0+b"),
            parse_version("1.0.0+a"),
        }
        self.assertEqual(len(versions), 2)
        self.assertEqual(
            {parse_version("1.0.0-alpha"): "unstable"}[Version(1, 0, 0, ("alpha",))],
            "unstable",
        )

    def _assert_total_order(self, texts: tuple[str, ...]) -> None:
        versions = [parse_version(text) for text in texts]
        for left_index, left in enumerate(versions):
            for right_index, right in enumerate(versions):
                if left_index == right_index:
                    expected = 0
                elif left_index < right_index:
                    expected = -1
                else:
                    expected = 1
                with self.subTest(left=texts[left_index], right=texts[right_index]):
                    self.assertEqual(compare_precedence(left, right), expected)


if __name__ == "__main__":
    unittest.main()
