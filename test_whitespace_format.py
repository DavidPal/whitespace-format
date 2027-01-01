"""Unit tests for the whitespace_format module."""

import argparse
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from typing import Optional
from unittest import mock

import whitespace_format
from whitespace_format import Change
from whitespace_format import ChangeType
from whitespace_format import find_most_common_new_line_marker

ENCODINGS = [
    "UTF-8",
    "ascii",
    "big5",
    "cp1250",
    "cp1252",
    "cp1252",
    "cp437",
    "cp850",
    "euc_jp",
    "euc_kr",
    "gb18030",
    "iso-8859-1",
    "iso-8859-2",
    "iso8859-15",
    "iso8859-2",
    "koi8-r",
    "latin-1",
    "shift_jis",
    "utf-16",
    "utf-8",
    "utf-8-sig",
]


def extract_version_from_pyproject() -> Optional[str]:
    """Extracts the version from the pyproject.toml file."""
    with open("pyproject.toml", "r", encoding="utf-8") as file:
        lines = file.readlines()

    for line in lines:
        match = re.match(r"^version\s+=\s+\"(.*)\"$", line)
        if match:
            return match.group(1)

    return None


class TestWhitespaceFormat(unittest.TestCase):
    """Unit tests for the whitespace_format module."""

    def test_check_version(self) -> None:
        """Verify that version numbers are the same in all places."""
        self.assertEqual(whitespace_format.VERSION, extract_version_from_pyproject())

    def test_escape_chars(self) -> None:
        """Tests escape_chars() function."""
        self.assertEqual(whitespace_format.escape_chars(""), "")
        self.assertEqual(whitespace_format.escape_chars("hello world"), "hello world")
        self.assertEqual(whitespace_format.escape_chars("\r"), "\\r")
        self.assertEqual(whitespace_format.escape_chars("\n"), "\\n")
        self.assertEqual(whitespace_format.escape_chars("\t"), "\\t")
        self.assertEqual(whitespace_format.escape_chars("\v"), "\\v")
        self.assertEqual(whitespace_format.escape_chars("\f"), "\\f")

    def test_is_valid_encoding(self) -> None:
        """Tests is_valid_encoding() function."""
        for encoding in ENCODINGS:
            with self.subTest(encoding=encoding):
                self.assertTrue(whitespace_format.is_valid_encoding(encoding))
        for encoding in ["", "no-such-encoding", "hex", "base64", "rot13", "null\0character"]:
            with self.subTest(encoding=encoding):
                self.assertFalse(whitespace_format.is_valid_encoding(encoding))

    def test_read_file_content_windows(self) -> None:
        """Tests read_file_content() function."""
        file_content, read_error = whitespace_format.read_file_content(
            "test_data/windows-end-of-line-markers.txt",
            argparse.Namespace(encoding="utf-8", quiet=False, color=True),
        )
        self.assertIsNone(read_error)
        self.assertEqual(file_content, file_content.strip() + "\r\n")

    def test_read_file_content_linux(self) -> None:
        """Tests read_file_content() function."""
        file_content, read_error = whitespace_format.read_file_content(
            "test_data/linux-end-of-line-markers.txt",
            argparse.Namespace(encoding="utf-8", quiet=False, color=True),
        )
        self.assertIsNone(read_error)
        self.assertEqual(file_content, file_content.strip() + "\n")

    def test_read_file_content_mac(self) -> None:
        """Tests read_file_content() function."""
        file_content, read_error = whitespace_format.read_file_content(
            "test_data/mac-end-of-line-markers.txt",
            argparse.Namespace(encoding="utf-8", quiet=False, color=True),
        )
        self.assertIsNone(read_error)
        self.assertEqual(file_content, file_content.strip() + "\r")

    def test_read_file_content_non_utf8(self) -> None:
        """Tests that read_file_content() returns an error if the file is not valid UTF-8."""
        file_content, read_error = whitespace_format.read_file_content(
            "test_data/non-utf8-characters-iso-8859-2.txt",
            argparse.Namespace(encoding="utf-8", quiet=False, color=True),
        )
        self.assertIsInstance(read_error, UnicodeDecodeError)
        self.assertEqual(file_content, "")

    def test_read_file_content_iso_8859_2(self) -> None:
        """Tests that read_file_content() can read file in a different encoding."""
        file_content, read_error = whitespace_format.read_file_content(
            "test_data/non-utf8-characters-iso-8859-2.txt",
            argparse.Namespace(encoding="iso-8859-2", quiet=False, color=True),
        )
        self.assertIsNone(read_error)
        self.assertEqual(
            file_content.splitlines()[1],
            "Kŕdeľ šťastných ďatľov učí pri ústí Váhu mĺkveho koňa obhrýzať kôru a žrať čerstvé mäso.",
        )

    def test_write_file(self) -> None:
        """Tests that write_file() encodes text, preserves new line markers and overwrites."""
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "file.txt"
            for file_content in ["linux\n\nwindows\r\nmac\r", "\u017elu\u0165\n", ""]:
                for encoding in ["utf-8", "utf-16-le", "iso-8859-2"]:
                    with self.subTest(file_content=file_content, encoding=encoding):
                        path.write_bytes(b"old content that is longer than the new content")
                        write_error = whitespace_format.write_file(
                            str(path),
                            file_content,
                            argparse.Namespace(encoding=encoding),
                        )
                        self.assertIsNone(write_error)
                        self.assertEqual(path.read_bytes(), file_content.encode(encoding))

    def test_find_all_files_recursively(self) -> None:
        """Tests find_all_files_recursively() function."""
        self.assertEqual(
            [
                str(pathlib.Path(".github/workflows/build.yaml")),
                str(pathlib.Path(".github/workflows/publish-to-pypi.yaml")),
                str(pathlib.Path(".github/workflows/publish-to-test-pypi.yaml")),
            ],
            whitespace_format.find_all_files_recursively(".github", False),
        )
        self.assertEqual(
            [
                str(pathlib.Path(".github/workflows/build.yaml")),
                str(pathlib.Path(".github/workflows/publish-to-pypi.yaml")),
                str(pathlib.Path(".github/workflows/publish-to-test-pypi.yaml")),
            ],
            whitespace_format.find_all_files_recursively(".github/", True),
        )
        self.assertEqual(
            [
                str(pathlib.Path(".github/../test_data/linux-end-of-line-markers.txt")),
                str(pathlib.Path(".github/../test_data/mac-end-of-line-markers.txt")),
                str(pathlib.Path(".github/../test_data/non-utf8-characters-iso-8859-2.txt")),
                str(pathlib.Path(".github/../test_data/windows-end-of-line-markers.txt")),
            ],
            whitespace_format.find_all_files_recursively(".github/../test_data/", True),
        )

    def test_is_whitespace_only(self) -> None:
        """Tests is_whitespace_only() function."""
        self.assertTrue(whitespace_format.is_whitespace_only(""))
        self.assertTrue(whitespace_format.is_whitespace_only("    "))
        self.assertTrue(whitespace_format.is_whitespace_only("\n\n\n"))
        self.assertTrue(whitespace_format.is_whitespace_only("\r\r\r"))
        self.assertTrue(whitespace_format.is_whitespace_only(" \t\n\r"))
        self.assertTrue(whitespace_format.is_whitespace_only("\t\v\f\n\r "))
        self.assertFalse(whitespace_format.is_whitespace_only("hello"))
        self.assertFalse(whitespace_format.is_whitespace_only("hello world\n"))

    def test_find_files_to_process__exclude(self) -> None:
        """Tests that the --exclude matches directories with "/" on every operating system."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = pathlib.Path(temporary_directory)
            for file_name in [".git/config", "data/out/kept.txt", "out/excluded.txt", "kept.txt"]:
                (root / file_name).parent.mkdir(parents=True, exist_ok=True)
                (root / file_name).touch()

            root_regex = re.escape(root.as_posix())
            self.assertEqual(
                [str(root / "data" / "out" / "kept.txt"), str(root / "kept.txt")],
                whitespace_format.find_files_to_process(
                    [str(root)],
                    argparse.Namespace(
                        exclude=rf"\.git/|^{root_regex}/out/",
                        follow_symlinks=False,
                    ),
                ),
            )

    def test_exclude__relative_paths(self) -> None:
        """A direct path with ./ should match the same exclusions as a directory search."""
        arguments = argparse.Namespace(exclude="^test_data/", follow_symlinks=False)
        for path in ["./test_data/linux-end-of-line-markers.txt", "./test_data"]:
            with self.subTest(path=path):
                self.assertEqual([], whitespace_format.find_files_to_process([path], arguments))
        self.assertTrue(whitespace_format.is_excluded("./tmp/foo.txt", r"^\./tmp/"))
        self.assertTrue(whitespace_format.is_excluded("././tmp/foo.txt", "^tmp/"))
        self.assertFalse(whitespace_format.is_excluded("./data/tmp/foo.txt", "^tmp/"))

    def test_is_excluded__windows(self) -> None:
        """Tests is_excluded() function with the Windows path separator."""
        with mock.patch("whitespace_format.os.sep", "\\"):
            for file_name in ["tmp\\foo.txt", "tmp/foo.txt", ".\\tmp\\foo.txt", "./tmp/foo.txt"]:
                for regex in ["^tmp/", r"^tmp\\", r"^tmp[/\\]"]:
                    with self.subTest(file_name=file_name, regex=regex):
                        self.assertTrue(whitespace_format.is_excluded(file_name, regex))
            self.assertFalse(whitespace_format.is_excluded("data\\tmp\\foo.txt", "^tmp/"))

    def test_is_excluded__linux(self) -> None:
        """Tests that a backslash is an ordinary character in a Linux path."""
        with mock.patch("whitespace_format.os.sep", "/"):
            self.assertTrue(whitespace_format.is_excluded("tmp/foo.txt", "^tmp/"))
            self.assertFalse(whitespace_format.is_excluded("data/tmp/foo.txt", "^tmp/"))
            self.assertFalse(whitespace_format.is_excluded("tmp\\foo.txt", "^tmp/"))
            self.assertFalse(whitespace_format.is_excluded("tmp/foo.txt", r"^tmp\\"))

    def test_find_most_common_new_line_marker(self) -> None:
        """Tests find_most_common_new_line_marker() function."""
        self.assertEqual(find_most_common_new_line_marker(""), "\n")
        self.assertEqual(find_most_common_new_line_marker("\n"), "\n")
        self.assertEqual(find_most_common_new_line_marker("\r"), "\r")
        self.assertEqual(find_most_common_new_line_marker("\r\n"), "\r\n")
        self.assertEqual(find_most_common_new_line_marker("hello world"), "\n")
        self.assertEqual(find_most_common_new_line_marker("a\rb\nc\n"), "\n")
        self.assertEqual(find_most_common_new_line_marker("a\rb\rc\r\n"), "\r")
        self.assertEqual(find_most_common_new_line_marker("a\r\nb\r\nc\n"), "\r\n")
        self.assertEqual(find_most_common_new_line_marker("\n\n\r\r\r\n\r\n"), "\n")
        self.assertEqual(find_most_common_new_line_marker("\n\r\r\r\n\r\n"), "\r\n")
        self.assertEqual(find_most_common_new_line_marker("\n\r\r\r\n"), "\r")

    def test_format_file_content__do_nothing(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("hello\r\nworld\n", []),
            whitespace_format.format_file_content(
                "hello\r\nworld\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_empty_files__ignore(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("", []),
            whitespace_format.format_file_content(
                "",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_empty_files__empty(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("", []),
            whitespace_format.format_file_content(
                "",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="empty",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_empty_files__one_line__auto(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "\n",
                [Change(ChangeType.REPLACED_EMPTY_FILE_WITH_ONE_LINE, 1)],
            ),
            whitespace_format.format_file_content(
                "",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="one-line",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_empty_files__one_line__linux(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "\n",
                [Change(ChangeType.REPLACED_EMPTY_FILE_WITH_ONE_LINE, 1)],
            ),
            whitespace_format.format_file_content(
                "",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="linux",
                    normalize_empty_files="one-line",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_empty_files__one_line__windows(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "\r\n",
                [Change(ChangeType.REPLACED_EMPTY_FILE_WITH_ONE_LINE, 1)],
            ),
            whitespace_format.format_file_content(
                "",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="windows",
                    normalize_empty_files="one-line",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_empty_files__one_line__mac(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "\r",
                [Change(ChangeType.REPLACED_EMPTY_FILE_WITH_ONE_LINE, 1)],
            ),
            whitespace_format.format_file_content(
                "",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="mac",
                    normalize_empty_files="one-line",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__whitespace_only_file__ignore(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("   ", []),
            whitespace_format.format_file_content(
                "   ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__whitespace_only_file__empty(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("", [Change(ChangeType.REPLACED_WHITESPACE_ONLY_FILE_WITH_EMPTY_FILE, 1)]),
            whitespace_format.format_file_content(
                "   ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="empty",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__whitespace_only_file__one_line__auto(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("\n", [Change(ChangeType.REPLACED_WHITESPACE_ONLY_FILE_WITH_ONE_LINE, 1)]),
            whitespace_format.format_file_content(
                "   ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="one-line",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__whitespace_only_file__one_line__linux(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("\n", [Change(ChangeType.REPLACED_WHITESPACE_ONLY_FILE_WITH_ONE_LINE, 1)]),
            whitespace_format.format_file_content(
                "   ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="linux",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="one-line",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__whitespace_only_file__one_line__windows(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("\r\n", [Change(ChangeType.REPLACED_WHITESPACE_ONLY_FILE_WITH_ONE_LINE, 1)]),
            whitespace_format.format_file_content(
                "   ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="windows",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="one-line",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__whitespace_only_file__one_line__mac(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("\r", [Change(ChangeType.REPLACED_WHITESPACE_ONLY_FILE_WITH_ONE_LINE, 1)]),
            whitespace_format.format_file_content(
                "   ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="mac",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="one-line",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__add_new_line_marker__auto(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld  \r\n",
                [Change(ChangeType.ADDED_NEW_LINE_MARKER_TO_END_OF_FILE, 3)],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=True,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__add_new_line_marker__linux(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld  \n",
                [Change(ChangeType.ADDED_NEW_LINE_MARKER_TO_END_OF_FILE, 3)],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=True,
                    new_line_marker="linux",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__add_new_line_marker__windows(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld  \r\n",
                [Change(ChangeType.ADDED_NEW_LINE_MARKER_TO_END_OF_FILE, 3)],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=True,
                    new_line_marker="windows",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__add_new_line_marker__mac(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld  \r",
                [Change(ChangeType.ADDED_NEW_LINE_MARKER_TO_END_OF_FILE, 3)],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=True,
                    new_line_marker="mac",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_new_line_marker_from_end_of_file_1(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld  ",
                [Change(ChangeType.REMOVED_NEW_LINE_MARKER_FROM_END_OF_FILE, 3)],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  \n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=True,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_new_line_marker_from_end_of_file_2(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld  ",
                [
                    Change(ChangeType.REMOVED_TRAILING_EMPTY_LINES, 4),
                    Change(ChangeType.REMOVED_NEW_LINE_MARKER_FROM_END_OF_FILE, 3),
                ],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  \n\r\n\r",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=True,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=True,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_new_line_marker_from_end_of_file_3(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("", []),
            whitespace_format.format_file_content(
                "",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=True,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_new_line_marker_from_end_of_file_4(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("hello", []),
            whitespace_format.format_file_content(
                "hello",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=True,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_new_line_marker_from_end_of_file_5(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld  ",
                [
                    Change(ChangeType.REMOVED_NEW_LINE_MARKER_FROM_END_OF_FILE, 3),
                ],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  \n\r\n\r",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=True,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_new_line_markers__auto(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\r\nworld  \r\n",
                [Change(ChangeType.REPLACED_NEW_LINE_MARKER, 2, "\r", "\r\n")],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  \r\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=True,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_new_line_markers__linux(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\n\nworld  \n",
                [
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 1, "\r\n", "\n"),
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 2, "\r", "\n"),
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 3, "\r\n", "\n"),
                ],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  \r\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="linux",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=True,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_new_line_markers__windows(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\r\nworld  \r\n",
                [Change(ChangeType.REPLACED_NEW_LINE_MARKER, 2, "\r", "\r\n")],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  \r\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="windows",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=True,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__normalize_new_line_markers__mac(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\rworld  \r",
                [
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 1, "\r\n", "\r"),
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 3, "\r\n", "\r"),
                ],
            ),
            whitespace_format.format_file_content(
                "hello\r\n\rworld  \r\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="mac",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=True,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_leading_empty_lines_1(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld\r\n\n\n\n\n\n",
                [
                    Change(ChangeType.REMOVED_LEADING_EMPTY_LINES, 1),
                ],
            ),
            whitespace_format.format_file_content(
                "\r\r\n\nhello\r\n\rworld\r\n\n\n\n\n\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=True,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_leading_empty_lines_2(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "   \r\n   \nhello\r\n\rworld\r\n\n\n\n\n\n",
                [Change(ChangeType.REMOVED_LEADING_EMPTY_LINES, 1)],
            ),
            whitespace_format.format_file_content(
                "\r   \r\n   \nhello\r\n\rworld\r\n\n\n\n\n\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=True,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_leading_empty_lines__remove_trailing_whitespace(
        self,
    ) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld\r\n\n\n\n\n\n",
                [
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 2),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 3),
                    Change(ChangeType.REMOVED_LEADING_EMPTY_LINES, 1),
                ],
            ),
            whitespace_format.format_file_content(
                "\r   \r\n   \nhello\r\n\rworld\r\n\n\n\n\n\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=True,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_empty_lines_1(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("hello\r\n\rworld\r\n", [Change(ChangeType.REMOVED_TRAILING_EMPTY_LINES, 4)]),
            whitespace_format.format_file_content(
                "hello\r\n\rworld\r\n\n\n\n\n\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=True,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_empty_lines_2(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello   \r\n\rworld   \r\n   \n",
                [Change(ChangeType.REMOVED_TRAILING_EMPTY_LINES, 5)],
            ),
            whitespace_format.format_file_content(
                "hello   \r\n\rworld   \r\n   \n\n\n\r\n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=True,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_whitespace_1(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("hello world", [Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 1)]),
            whitespace_format.format_file_content(
                "hello world   ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_whitespace_2(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("hello\r\n\rworld", [Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 3)]),
            whitespace_format.format_file_content(
                "hello\r\n\rworld   ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_whitespace_3(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello\r\n\rworld",
                [
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 1),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 2),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 3),
                ],
            ),
            whitespace_format.format_file_content(
                "hello \t  \r\n \t  \rworld   ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_whitespace_4(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello world\n\n\n",
                [
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 1),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 3),
                ],
            ),
            whitespace_format.format_file_content(
                "hello world   \n\n   \n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_whitespace_5(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello world\n\n\n",
                [
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 1),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 3),
                ],
            ),
            whitespace_format.format_file_content(
                "hello world   \f  \n\n \v \n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_whitespace_6(self) -> None:
        """Tests that the new line marker before a whitespace-only last line is preserved."""
        self.assertEqual(
            (
                "hello\n",
                [Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 2)],
            ),
            whitespace_format.format_file_content(
                "hello\n    ",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_whitespace_and_normalize_non_standard_whitespace_1(
        self,
    ) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello world\n\n\n",
                [
                    Change(ChangeType.REMOVED_NONSTANDARD_WHITESPACE, 1, "\f", ""),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 1),
                    Change(ChangeType.REMOVED_NONSTANDARD_WHITESPACE, 3, "\v", ""),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 3),
                ],
            ),
            whitespace_format.format_file_content(
                "hello world   \f  \n\n \v \n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="remove",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_whitespace_and_normalize_non_standard_whitespace_2(
        self,
    ) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello world\n\n\n",
                [
                    Change(ChangeType.REPLACED_NONSTANDARD_WHITESPACE, 1, "\f", " "),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 1),
                    Change(ChangeType.REPLACED_NONSTANDARD_WHITESPACE, 3, "\v", " "),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 3),
                ],
            ),
            whitespace_format.format_file_content(
                "hello world   \f  \n\n \v \n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="replace",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_trailing_whitespace_and_remove_trailing_empty_lines(
        self,
    ) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello world\n",
                [
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 1),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 3),
                    Change(ChangeType.REMOVED_TRAILING_EMPTY_LINES, 2),
                ],
            ),
            whitespace_format.format_file_content(
                "hello world   \n\n   \n",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=True,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__replace_tabs_with_spaces__ignore(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("\t", []),
            whitespace_format.format_file_content(
                "\t",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-47,
                ),
            ),
        )

    def test_format_file_content__replace_tabs_with_spaces__0(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("hello", [Change(ChangeType.REMOVED_TAB, 1)]),
            whitespace_format.format_file_content(
                "\thello",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=0,
                ),
            ),
        )

    def test_format_file_content__replace_tabs_with_spaces__3(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            ("   hello", [Change(ChangeType.REPLACED_TAB_WITH_SPACES, 1, "\t", "   ")]),
            whitespace_format.format_file_content(
                "\thello",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=False,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=3,
                ),
            ),
        )

    def test_format_file_content__remove_new_line_marker_from_end_of_file__remove_trailing_empty_lines(
        self,
    ) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                "hello   ",
                [
                    Change(ChangeType.REMOVED_TRAILING_EMPTY_LINES, 2),
                    Change(ChangeType.REMOVED_NEW_LINE_MARKER_FROM_END_OF_FILE, 1),
                ],
            ),
            whitespace_format.format_file_content(
                "hello   \n\r\n\r",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=True,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=True,
                    remove_trailing_whitespace=False,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__remove_new_line_marker__remove_trailing_empty_lines__remove_trailing_whitespace(
        self,
    ) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                " hello\r\n  world",
                [
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 1),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 2),
                    Change(ChangeType.REMOVED_TRAILING_EMPTY_LINES, 3),
                    Change(ChangeType.REMOVED_NEW_LINE_MARKER_FROM_END_OF_FILE, 2),
                ],
            ),
            whitespace_format.format_file_content(
                " hello  \r\n  world \t  \n\r\n\r",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=False,
                    new_line_marker="auto",
                    normalize_empty_files="ignore",
                    normalize_new_line_markers=False,
                    normalize_non_standard_whitespace="ignore",
                    normalize_whitespace_only_files="ignore",
                    remove_new_line_marker_from_end_of_file=True,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=True,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__comprehensive__1(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                " hello\n world\n",
                [
                    Change(ChangeType.REPLACED_NONSTANDARD_WHITESPACE, 1, "\v", " "),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 1),
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 1, "\r\n", "\n"),
                    Change(ChangeType.REPLACED_NONSTANDARD_WHITESPACE, 2, "\f", " "),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 2),
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 3, "\r\n", "\n"),
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 4, "\r", "\n"),
                    Change(ChangeType.REMOVED_TRAILING_EMPTY_LINES, 3),
                ],
            ),
            whitespace_format.format_file_content(
                "\vhello  \r\n\fworld \t  \n\r\n\r",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=True,
                    new_line_marker="linux",
                    normalize_empty_files="empty",
                    normalize_new_line_markers=True,
                    normalize_non_standard_whitespace="replace",
                    normalize_whitespace_only_files="empty",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=False,
                    remove_trailing_empty_lines=True,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__comprehensive__2(self) -> None:
        """Tests format_file_content() function."""
        self.assertEqual(
            (
                " hello\n world\n",
                [
                    Change(ChangeType.REPLACED_NONSTANDARD_WHITESPACE, 2, "\v", " "),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 2),
                    Change(ChangeType.REPLACED_NONSTANDARD_WHITESPACE, 3, "\v", " "),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 3),
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 3, "\r\n", "\n"),
                    Change(ChangeType.REPLACED_NONSTANDARD_WHITESPACE, 4, "\f", " "),
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 4),
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 5, "\r\n", "\n"),
                    Change(ChangeType.REPLACED_NEW_LINE_MARKER, 6, "\r", "\n"),
                    Change(ChangeType.REMOVED_LEADING_EMPTY_LINES, 1),
                    Change(ChangeType.REMOVED_TRAILING_EMPTY_LINES, 5),
                ],
            ),
            whitespace_format.format_file_content(
                "\r\n\v\n\vhello  \r\n\fworld \t  \n\r\n\r",
                argparse.Namespace(
                    add_new_line_marker_at_end_of_file=True,
                    new_line_marker="linux",
                    normalize_empty_files="empty",
                    normalize_new_line_markers=True,
                    normalize_non_standard_whitespace="replace",
                    normalize_whitespace_only_files="empty",
                    remove_new_line_marker_from_end_of_file=False,
                    remove_leading_empty_lines=True,
                    remove_trailing_empty_lines=True,
                    remove_trailing_whitespace=True,
                    replace_tabs_with_spaces=-1,
                ),
            ),
        )

    def test_format_file_content__opinionated_options__whitespace_only_last_line(self) -> None:
        """Tests the opinionated options from README.md on a file with whitespace-only last line.

        The new line marker before the last line must be preserved,
        and formatting the file a second time must have no effect.
        """
        parsed_arguments = argparse.Namespace(
            add_new_line_marker_at_end_of_file=True,
            new_line_marker="linux",
            normalize_empty_files="empty",
            normalize_new_line_markers=True,
            normalize_non_standard_whitespace="ignore",
            normalize_whitespace_only_files="empty",
            remove_new_line_marker_from_end_of_file=False,
            remove_leading_empty_lines=True,
            remove_trailing_empty_lines=True,
            remove_trailing_whitespace=True,
            replace_tabs_with_spaces=-1,
        )
        self.assertEqual(
            ("hello\n", [Change(ChangeType.REMOVED_TRAILING_WHITESPACE, 2)]),
            whitespace_format.format_file_content("hello\n    ", parsed_arguments),
        )
        self.assertEqual(
            ("hello\n", []),
            whitespace_format.format_file_content("hello\n", parsed_arguments),
        )

    def test_parse_command_line__remove_new_line_marker_implies_remove_trailing_empty_lines(
        self,
    ) -> None:
        """Tests parse_command_line() function."""
        with mock.patch(
            "sys.argv",
            ["whitespace-format", "--remove-new-line-marker-from-end-of-file", "foo.txt"],
        ):
            parsed_arguments = whitespace_format.parse_command_line()
        self.assertTrue(parsed_arguments.remove_new_line_marker_from_end_of_file)
        self.assertTrue(parsed_arguments.remove_trailing_empty_lines)

    def test_parse_command_line__invalid_encoding(self) -> None:
        """Tests that parse_command_line() rejects an invalid encoding."""
        arguments = ["whitespace-format", "--encoding=hex", "foo.txt"]
        with mock.patch("sys.argv", arguments), mock.patch(
            "argparse.ArgumentParser.error",
        ) as mock_error:
            whitespace_format.parse_command_line()
        self.assertEqual(
            mock_error.call_args_list,
            [mock.call("argument --encoding: invalid encoding: 'hex'")],
        )


class EndToEndTests(unittest.TestCase):
    """End-to-end tests for the whitespace_format script as a whole."""

    def test_missing_input(self) -> None:
        """Report missing inputs and continue processing the remaining files."""
        with tempfile.TemporaryDirectory() as directory:
            missing = pathlib.Path(directory) / "missing.txt"
            path = pathlib.Path(directory) / "file.txt"
            path.write_bytes(b"hello  \n")
            result = subprocess.run(  # noqa: S603
                [
                    sys.executable,
                    "whitespace_format.py",
                    "--remove-trailing-whitespace",
                    str(missing),
                    str(path),
                ],
                capture_output=True,
                check=False,
            )
            self.assertEqual(2, result.returncode)
            self.assertIn(b"missing.txt", result.stdout)
            self.assertEqual(b"", result.stderr)
            self.assertEqual(b"hello\n", path.read_bytes())

    def test_missing_input_check_only(self) -> None:
        """Report missing inputs and continue processing the remaining files."""
        with tempfile.TemporaryDirectory() as directory:
            missing = pathlib.Path(directory) / "missing.txt"
            path = pathlib.Path(directory) / "file.txt"
            path.write_bytes(b"hello  \n")
            result = subprocess.run(  # noqa: S603
                [
                    sys.executable,
                    "whitespace_format.py",
                    "--remove-trailing-whitespace",
                    "--check-only",
                    str(missing),
                    str(path),
                ],
                capture_output=True,
                check=False,
            )
            self.assertEqual(2, result.returncode)
            self.assertIn(b"missing.txt", result.stdout)
            self.assertEqual(b"", result.stderr)
            self.assertEqual(b"hello  \n", path.read_bytes())

    def test_quiet_mode(self) -> None:
        """Tests that --quiet does not print anything even when changes are made."""
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "file.txt"
            path.write_bytes(b"a  \nb  \n")
            result = subprocess.run(  # noqa: S603
                [
                    sys.executable,
                    "whitespace_format.py",
                    "--quiet",
                    "--remove-trailing-whitespace",
                    str(path),
                ],
                capture_output=True,
                check=False,
            )
            self.assertEqual(0, result.returncode, 0)
            self.assertEqual(b"", result.stdout)
            self.assertEqual(b"", result.stderr)
            self.assertEqual(b"a\nb\n", path.read_bytes())

    def test_quiet_mode_check_only(self) -> None:
        """Tests that --quiet --check-only does not print anything even when changes need to be made."""
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "file.txt"
            path.write_bytes(b"a  \nb  \n")
            result = subprocess.run(  # noqa: S603
                [
                    sys.executable,
                    "whitespace_format.py",
                    "--quiet",
                    "--remove-trailing-whitespace",
                    "--check-only",
                    str(path),
                ],
                capture_output=True,
                check=False,
            )
            self.assertEqual(1, result.returncode)
            self.assertEqual(b"", result.stdout)
            self.assertEqual(b"", result.stderr)
            self.assertEqual(b"a  \nb  \n", path.read_bytes())

    def test_different_console_encodings(self) -> None:
        """Tests script works on platforms with other console encoding.

        In particular, Python on Windows often uses cp1252 encoding.
        """
        for encoding in ENCODINGS:
            with self.subTest(encoding=encoding), tempfile.TemporaryDirectory() as directory:
                path1 = pathlib.Path(directory) / f"file1-{encoding}.txt"
                path1.write_bytes(b"hello  \n")
                path2 = pathlib.Path(directory) / f"file2-{encoding}.txt"
                path2.write_bytes(b"hello\n")
                result = subprocess.run(  # noqa: S603
                    [
                        sys.executable,
                        "whitespace_format.py",
                        "--remove-trailing-whitespace",
                        "--verbose",
                        str(path1),
                        str(path2),
                    ],
                    env={**os.environ, "PYTHONIOENCODING": encoding},
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0)
                self.assertEqual(b"", result.stderr)
                self.assertEqual(b"hello\n", path1.read_bytes())
                self.assertEqual(b"hello\n", path2.read_bytes())

    def test_different_console_encodings_check_only(self) -> None:
        """Tests script works on platforms with other console encoding with --check-only flag.

        In particular, Python on Windows often uses cp1252 encoding.
        """
        for encoding in ENCODINGS:
            with self.subTest(encoding=encoding), tempfile.TemporaryDirectory() as directory:
                path1 = pathlib.Path(directory) / f"file1-{encoding}.txt"
                path1.write_bytes(b"hello  \n")
                path2 = pathlib.Path(directory) / f"file2-{encoding}.txt"
                path2.write_bytes(b"hello\n")
                result = subprocess.run(  # noqa: S603
                    [
                        sys.executable,
                        "whitespace_format.py",
                        "--remove-trailing-whitespace",
                        "--check-only",
                        "--verbose",
                        str(path1),
                        str(path2),
                    ],
                    env={**os.environ, "PYTHONIOENCODING": encoding},
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(1, result.returncode)
                self.assertEqual(b"", result.stderr)
                self.assertEqual(b"hello  \n", path1.read_bytes())
                self.assertEqual(b"hello\n", path2.read_bytes())

    def test_regex_exclusion(self) -> None:
        """Tests the --exclude flag."""
        with tempfile.TemporaryDirectory() as root:
            path1 = pathlib.Path(root) / "tmp" / "file1.txt"
            path1.parent.mkdir()
            path1.write_bytes(b"hello  \n")
            path2 = pathlib.Path(root) / "file2.txt"
            path2.write_bytes(b"hello  \n")
            result = subprocess.run(  # noqa: S603
                [
                    sys.executable,
                    str(pathlib.Path("whitespace_format.py").resolve()),
                    "--remove-trailing-whitespace",
                    "--verbose",
                    "--exclude",
                    "^tmp/",
                    "tmp",
                    "file2.txt",
                ],
                cwd=root,
                capture_output=True,
                check=True,
            )
            self.assertEqual(0, result.returncode)
            self.assertEqual(b"", result.stderr)
            self.assertEqual(b"hello  \n", path1.read_bytes())
            self.assertEqual(b"hello\n", path2.read_bytes())


if __name__ == "__main__":
    unittest.main()
