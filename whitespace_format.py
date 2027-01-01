#!/usr/bin/env python

"""Formatter of whitespace in text files.

Author: David Pal <davidko.pal@gmail.com>
Date: 2023 - 2026
License: MIT License

Usage:

   python whitespace_format.py [OPTIONS] [FILES ...]
"""

from __future__ import annotations

import argparse
import dataclasses
import os
import pathlib
import re
import sys
from enum import Enum
from typing import List
from typing import Optional
from typing import Tuple

VERSION = "0.0.23"

# Regular expression that does NOT match any string.
UNMATCHABLE_REGEX = "$."

# Whitespace characters
CARRIAGE_RETURN = "\r"
LINE_FEED = "\n"
SPACE = " "
TAB = "\t"
VERTICAL_TAB = "\v"
FORM_FEED = "\f"

WHITESPACE_CHARACTERS = {
    CARRIAGE_RETURN,
    LINE_FEED,
    SPACE,
    TAB,
    VERTICAL_TAB,
    FORM_FEED,
}

NEW_LINE_MARKERS = {
    "windows": "\r\n",
    "linux": "\n",
    "mac": "\r",
}

COLORS = {
    "RESET_ALL": "\033[0m",
    "BOLD": "\033[1m",
    "DIM": "\033[2m",
    "UNDERLINE": "\033[4m",
    "BLINK": "\033[5m",
    "REVERSE": "\033[7m",
    "HIDDEN": "\033[8m",
    "BLACK": "\033[30m",
    "RED": "\033[31m",
    "GREEN": "\033[32m",
    "YELLOW": "\033[33m",
    "BLUE": "\033[34m",
    "MAGENTA": "\033[35m",
    "CYAN": "\033[36m",
    "LIGHT_GRAY": "\033[37m",
    "DARK_GRAY": "\033[90m",
    "LIGHT_RED": "\033[91m",
    "LIGHT_GREEN": "\033[92m",
    "LIGHT_YELLOW": "\033[93m",
    "LIGHT_BLUE": "\033[94m",
    "LIGHT_MAGENTA": "\033[95m",
    "LIGHT_CYAN": "\033[96m",
    "WHITE": "\033[97m",
}

ESCAPE_TRANSLATION_TABLE = str.maketrans(
    {
        CARRIAGE_RETURN: "\\r",
        LINE_FEED: "\\n",
        TAB: "\\t",
        VERTICAL_TAB: "\\v",
        FORM_FEED: "\\f",
    },
)


class ChangeType(Enum):
    """Type of change that happened to a file."""

    # A new line marker was added to the end of the file (because it was missing).
    ADDED_NEW_LINE_MARKER_TO_END_OF_FILE = 1

    # A new line marker was removed from the end of the file.
    REMOVED_NEW_LINE_MARKER_FROM_END_OF_FILE = 2

    # A new line marker was replaced by another one.
    REPLACED_NEW_LINE_MARKER = 3

    # Whitespace at the end of a line was removed.
    REMOVED_TRAILING_WHITESPACE = 4

    # Empty line(s) at the beginning of file were removed.
    REMOVED_LEADING_EMPTY_LINES = 5

    # Empty line(s) at the end of file were removed.
    REMOVED_TRAILING_EMPTY_LINES = 6

    # An empty file was replaced by a file consisting of single empty line.
    REPLACED_EMPTY_FILE_WITH_ONE_LINE = 7

    # A file consisting of only whitespace was replaced by an empty file.
    REPLACED_WHITESPACE_ONLY_FILE_WITH_EMPTY_FILE = 8

    # A file consisting of only whitespace was replaced by a file consisting of single empty line.
    REPLACED_WHITESPACE_ONLY_FILE_WITH_ONE_LINE = 9

    # A tab character was replaced by space character(s).
    REPLACED_TAB_WITH_SPACES = 10

    # A tab character was removed.
    REMOVED_TAB = 11

    # A non-standard whitespace character (`\f` or `\v`) was replaced by a space character.
    REPLACED_NONSTANDARD_WHITESPACE = 12

    # A non-standard whitespace character (`\f` or `\v`) was removed.
    REMOVED_NONSTANDARD_WHITESPACE = 13


@dataclasses.dataclass
class Change:
    """Description of a change of the content of a file."""

    change_type: ChangeType
    line_number: int
    changed_from: str = ""
    changed_to: str = ""

    def message(self, check_only: bool) -> str:
        """Returns a message describing the change."""
        if self.change_type == ChangeType.ADDED_NEW_LINE_MARKER_TO_END_OF_FILE:
            if check_only:
                return "New line marker needs to be added at the end of the file."
            return "New line marker was added at the end of the file."

        if self.change_type == ChangeType.REMOVED_NEW_LINE_MARKER_FROM_END_OF_FILE:
            if check_only:
                return "New line marker needs to be removed from the end of the file."
            return "New line marker was removed from the end of the file."

        if self.change_type == ChangeType.REPLACED_NEW_LINE_MARKER:
            if check_only:
                return (
                    f"New line marker '{escape_chars(self.changed_from)}' "
                    f"needs to be replaced by '{escape_chars(self.changed_to)}'."
                )
            return (
                f"New line marker '{escape_chars(self.changed_from)}' "
                f"was replaced by '{escape_chars(self.changed_to)}'."
            )

        if self.change_type == ChangeType.REMOVED_TRAILING_WHITESPACE:
            if check_only:
                return "Trailing whitespace needs to be removed."
            return "Trailing whitespace was removed."

        if self.change_type == ChangeType.REMOVED_LEADING_EMPTY_LINES:
            if check_only:
                return "Empty lines at the beginning of the file need to be removed."
            return "Empty lines at the beginning of the file were removed."

        if self.change_type == ChangeType.REMOVED_TRAILING_EMPTY_LINES:
            if check_only:
                return "Empty lines at the end of the file need to be removed."
            return "Empty lines at the end of the file were removed."

        if self.change_type == ChangeType.REPLACED_EMPTY_FILE_WITH_ONE_LINE:
            if check_only:
                return "Empty file needs to be replaced by single empty line."
            return "Empty file was replaced by a single empty line."

        if self.change_type == ChangeType.REPLACED_WHITESPACE_ONLY_FILE_WITH_EMPTY_FILE:
            if check_only:
                return "File consisting of only whitespace needs to be replaced by an empty file."
            return "File consisting of only whitespace was replaced by an empty file."

        if self.change_type == ChangeType.REPLACED_WHITESPACE_ONLY_FILE_WITH_ONE_LINE:
            if check_only:
                return (
                    "File consisting of only whitespace "
                    "needs to be replaced by a single empty line."
                )
            return "File consisting of only whitespace was replaced by a single empty line."

        if self.change_type == ChangeType.REPLACED_TAB_WITH_SPACES:
            if check_only:
                return "Tab character needs to be replaced by spaces or removed."
            return f"Tab character was replaced by {len(self.changed_to)} spaces."

        if self.change_type == ChangeType.REMOVED_TAB:
            if check_only:
                return "Tab character needs to be replaced by spaces or removed."
            return "Tab character was removed."

        if self.change_type == ChangeType.REPLACED_NONSTANDARD_WHITESPACE:
            if check_only:
                return (
                    f"Non-standard whitespace character '{escape_chars(self.changed_from)}' "
                    f"needs to be replaced by a space."
                )
            return (
                f"Non-standard whitespace character '{escape_chars(self.changed_from)}' "
                f"was replaced by a space."
            )

        if self.change_type == ChangeType.REMOVED_NONSTANDARD_WHITESPACE:
            if check_only:
                return (
                    f"Non-standard whitespace character '{escape_chars(self.changed_from)}' "
                    f"needs to be removed."
                )
            return (
                f"Non-standard whitespace character '{escape_chars(self.changed_from)}' "
                f"was removed."
            )

        raise ValueError(f"Unknown change type: {self.change_type}")

    def color_print(self, parsed_arguments: argparse.Namespace) -> None:
        """Prints a message in color."""
        color_print(
            f"[BOLD][BLUE]-> line {self.line_number}: "
            f"[WHITE]{self.message(parsed_arguments.check_only)}[RESET_ALL]",
            parsed_arguments,
        )


def color_print(
    message: str,
    parsed_arguments: argparse.Namespace,
    *,
    end: str = "\n",
    force: bool = False,
) -> None:
    """Outputs a colored message."""
    if parsed_arguments.quiet and not force:
        return
    for color, code in COLORS.items():
        if parsed_arguments.color:
            message = message.replace(f"[{color}]", code)
        else:
            message = message.replace(f"[{color}]", "")
    print(message, end=end)


def escape_chars(text: str) -> str:
    """Escapes special characters in a string."""
    return text.translate(ESCAPE_TRANSLATION_TABLE)


def string_to_hex(text: str) -> str:
    """Converts a string into a human-readable hexadecimal representation.

    This function is for debugging purposes only. It is used only during development.

    Args:
        text: A string to convert to a hexadecimal representation.

    Returns:
        String where each character is replaced by a hexadecimal number.
    """
    return ":".join(f"{ord(character):02x}" for character in text)


def die(error_code: int, message: str = "") -> None:
    """Exits the script."""
    if message:
        print(message)
    sys.exit(error_code)


def is_valid_encoding(encoding: str) -> bool:
    """Determines if an encoding exists and can be used for reading and writing text files."""
    try:
        "".encode(encoding)
    except (LookupError, ValueError):
        # LookupError means that the encoding does not exist, or that it is not
        # a text encoding (e.g., 'hex'). ValueError means that the name is malformed.
        return False
    return True


def read_file_content(
    file_name: str,
    parsed_arguments: argparse.Namespace,
) -> Tuple[str, Optional[Exception]]:
    """Reads content of a file.

    New line markers are preserved in their original form.

    If the file cannot be opened, read or decoded, or if the encoding is not valid,
    the function prints a message and returns the error.

    Args:
        file_name: The name of the file to read.
        parsed_arguments: Parsed command line arguments.

    Returns:
        Pair consisting of the content of the file as a string and an optional error.
        New line markers are preserved in their original form.
    """
    try:
        with open(file_name, "r", encoding=parsed_arguments.encoding, newline="") as file:
            return file.read(), None
    except IOError as exception:
        color_print(
            f"[RED]Cannot read file[RESET_ALL] [WHITE][BOLD]{file_name}[RESET_ALL]: {exception}",
            parsed_arguments,
            force=True,
        )
        return "", exception
    except UnicodeError as exception:
        color_print(
            f"[RED]Cannot decode file[RESET_ALL] [WHITE][BOLD]{file_name}[RESET_ALL]: {exception}",
            parsed_arguments,
            force=True,
        )
        return "", exception
    except LookupError as exception:
        # The encoding does not exist, or it is not a text encoding (e.g., 'hex').
        color_print(
            f"[RED]Cannot use encoding[RESET_ALL] "
            f"[WHITE][BOLD]{parsed_arguments.encoding}[RESET_ALL]: "
            f"{exception}",
            parsed_arguments,
            force=True,
        )
        return "", exception
    except ValueError as exception:
        # The file name is invalid (e.g., it contains a null character).
        # UnicodeError is a subclass of ValueError and must be handled first.
        color_print(
            f"[RED]Invalid file name[RESET_ALL] [WHITE][BOLD]{file_name!r}[RESET_ALL]: {exception}",
            parsed_arguments,
            force=True,
        )
        return "", exception
    except MemoryError as exception:
        color_print(
            f"[RED]Cannot read file[RESET_ALL] [WHITE BOLD]{file_name}[RESET_ALL]: {exception}",
            parsed_arguments,
            force=True,
        )
        return "", exception


def write_file(
    file_name: str,
    file_content: str,
    parsed_arguments: argparse.Namespace,
) -> Optional[Exception]:
    """Writes data to a file.

    New line markers are written in their original form.

    If the content cannot be encoded or the file cannot be written, the function
    prints a message and returns the error.

    Args:
        file_name: The name of the file to write.
        file_content: The new content of the file.
        parsed_arguments: Parsed command line arguments.

    Returns:
        None if the file was written successfully, otherwise the error.
    """
    try:
        # Encode the content before opening the file. Opening the file for writing
        # erases it, and the original content would be lost if the encoding failed.
        encoded_file_content = file_content.encode(parsed_arguments.encoding)
        with open(file_name, "wb") as file:
            file.write(encoded_file_content)
    except IOError as exception:
        color_print(
            f"[RED]Cannot write file[RESET_ALL] [WHITE][BOLD]{file_name}[RESET_ALL]: {exception}",
            parsed_arguments,
            force=True,
        )
        return exception
    except UnicodeError as exception:
        color_print(
            f"[RED]Cannot encode file[RESET_ALL][WHITE][BOLD]{file_name}[RESET_ALL]: {exception}",
            parsed_arguments,
            force=True,
        )
        return exception
    except LookupError as exception:
        # The encoding does not exist, or it is not a text encoding (e.g., 'hex').
        color_print(
            f"[RED]Cannot use encoding[RESET_ALL] "
            f"[WHITE][BOLD]{parsed_arguments.encoding}[RESET_ALL]: "
            f"{exception}",
            parsed_arguments,
            force=True,
        )
        return exception
    except ValueError as exception:
        # The file name is invalid (e.g., it contains a null character).
        # UnicodeError is a subclass of ValueError and must be handled first.
        color_print(
            f"[RED]Invalid file name[RESET_ALL] [WHITE][BOLD]{file_name!r}[RESET_ALL]: {exception}",
            parsed_arguments,
            force=True,
        )
        return exception
    except MemoryError as exception:
        color_print(
            f"[RED]Cannot write file[RESET_ALL] [WHITE][BOLD]{file_name}[RESET_ALL]: {exception}",
            parsed_arguments,
            force=True,
        )
        return exception
    return None


def is_whitespace_only(text: str) -> bool:
    """Determines if a string consists of only whitespace characters."""
    return all(char in WHITESPACE_CHARACTERS for char in text)


def find_most_common_new_line_marker(text: str) -> str:
    """Returns the most common new line marker in a string.

    If there are ties, prefer Linux '\n' to Windows '\r\n' to Mac '\r'.
    If there are no new line markers, return Linux '\n'.

    Args:
        text: A string.

    Returns:
        Either '\n', or '\r\n' or '\r'.
    """
    # Every Windows new line marker contains one '\r' and one '\n'.
    windows_count = text.count("\r\n")
    mac_count = text.count(CARRIAGE_RETURN) - windows_count
    linux_count = text.count(LINE_FEED) - windows_count

    if mac_count > windows_count and mac_count > linux_count:
        return "\r"

    if windows_count > linux_count:
        return "\r\n"

    return "\n"


def format_file_content(
    file_content: str,
    parsed_arguments: argparse.Namespace,
) -> Tuple[str, List[Change]]:
    """Formats content of a file.

    The formatting options are specified in the parsed_arguments.

    Args:
        file_content: Content of the file.
        parsed_arguments: Parsed command line arguments.

    Returns:
        A pair consisting of the formatted file content and a list of changes.
    """
    # Scan the file for the most common new line marker only if the marker is not specified.
    output_new_line_marker = NEW_LINE_MARKERS.get(
        parsed_arguments.new_line_marker,
    ) or find_most_common_new_line_marker(file_content)

    # Handle an empty file.
    if not file_content:
        if parsed_arguments.normalize_empty_files in {"ignore", "empty"}:
            return "", []
        if parsed_arguments.normalize_empty_files == "one-line":
            return output_new_line_marker, [Change(ChangeType.REPLACED_EMPTY_FILE_WITH_ONE_LINE, 1)]

    # Handle a non-empty file consisting of whitespace only.
    if is_whitespace_only(file_content):
        if parsed_arguments.normalize_whitespace_only_files == "empty":
            return "", [Change(ChangeType.REPLACED_WHITESPACE_ONLY_FILE_WITH_EMPTY_FILE, 1)]
        if parsed_arguments.normalize_whitespace_only_files == "one-line":
            if file_content == output_new_line_marker:
                return file_content, []
            return output_new_line_marker, [
                Change(ChangeType.REPLACED_WHITESPACE_ONLY_FILE_WITH_ONE_LINE, 1),
            ]
        if parsed_arguments.normalize_whitespace_only_files == "ignore":
            return file_content, []

    # Index into the input buffer.
    i = 0

    # List of changes.
    changes: List[Change] = []

    # Line number. It is incremented every time we encounter a new end of line marker.
    line_number = 1

    # Number of non-empty lines in the output buffer.
    number_of_non_empty_lines = 0

    # Number of leading empty lines removed.
    number_of_empty_leading_lines_removed = 0

    # Index into the output buffer pointing just after the end of the last line,
    # including the last end of line marker.
    last_end_of_line_including_eol_marker = 0

    # Index into the output buffer pointing just after the last non-whitespace character.
    last_non_whitespace = 0

    # Index into the output buffer pointing just after the end of the last non-empty line,
    # excluding the last end of line marker.
    last_end_of_non_empty_line_excluding_eol_marker = 0

    # Index into the output buffer pointing just after the end of the last non-empty line,
    # including the last end of line marker.
    last_end_of_non_empty_line_including_eol_marker = 0

    # Line number of the last non-empty line.
    last_non_empty_line_number = 0

    # Formatted output. It is a list of individual characters, so that removing characters
    # from its end does not copy the rest of the output.
    output: List[str] = []

    while i < len(file_content):
        if file_content[i] in {CARRIAGE_RETURN, LINE_FEED}:
            # Parse the new line marker
            new_line_marker = ""
            if file_content[i] == LINE_FEED:
                new_line_marker = LINE_FEED
            elif i < len(file_content) - 1 and file_content[i + 1] == LINE_FEED:
                new_line_marker = "\r\n"
                # Windows new line marker consists of two characters.
                # Skip the extra character.
                i += 1
            else:
                new_line_marker = CARRIAGE_RETURN

            # Index into the output buffer pointing just after the last non-whitespace character
            # on the current line. If the current line is empty, it is pointing to the beginning
            # of the current line (i.e., just after the end of the previous line).
            last_non_whitespace_on_current_line = max(
                last_non_whitespace,
                last_end_of_line_including_eol_marker,
            )

            # Remove trailing whitespace.
            if (
                parsed_arguments.remove_trailing_whitespace
                and last_non_whitespace_on_current_line < len(output)
            ):
                changes.append(
                    Change(ChangeType.REMOVED_TRAILING_WHITESPACE, line_number),
                )
                del output[last_non_whitespace_on_current_line:]

            # Determine if the last line is empty.
            is_empty_line: bool = last_end_of_line_including_eol_marker == len(output)

            if (
                is_empty_line
                and parsed_arguments.remove_leading_empty_lines
                and number_of_non_empty_lines == 0
            ):
                # Remove the empty leading line.
                number_of_empty_leading_lines_removed += 1
            else:
                # Index into the output buffer pointing just after the end of the last line,
                # excluding the last end of line marker.
                last_end_of_line_excluding_eol_marker = len(output)

                # Add a new line marker.
                if (
                    parsed_arguments.normalize_new_line_markers
                    and output_new_line_marker != new_line_marker
                ):
                    changes.append(
                        Change(
                            ChangeType.REPLACED_NEW_LINE_MARKER,
                            line_number,
                            new_line_marker,
                            output_new_line_marker,
                        ),
                    )
                    output.extend(output_new_line_marker)
                else:
                    output.extend(new_line_marker)

                last_end_of_line_including_eol_marker = len(output)

                # Update position of last non-empty line.
                if not is_empty_line:
                    last_end_of_non_empty_line_excluding_eol_marker = (
                        last_end_of_line_excluding_eol_marker
                    )
                    last_end_of_non_empty_line_including_eol_marker = (
                        last_end_of_line_including_eol_marker
                    )
                    last_non_empty_line_number = line_number
                    number_of_non_empty_lines += 1

            line_number += 1

        elif file_content[i] == SPACE:
            output.append(file_content[i])

        elif file_content[i] == TAB:
            if parsed_arguments.replace_tabs_with_spaces < 0:
                output.append(file_content[i])
            elif parsed_arguments.replace_tabs_with_spaces > 0:
                changes.append(
                    Change(
                        ChangeType.REPLACED_TAB_WITH_SPACES,
                        line_number,
                        "\t",
                        parsed_arguments.replace_tabs_with_spaces * " ",
                    ),
                )
                output.extend(SPACE * parsed_arguments.replace_tabs_with_spaces)
            else:
                # Remove the tab character.
                changes.append(Change(ChangeType.REMOVED_TAB, line_number))

        elif file_content[i] in {VERTICAL_TAB, FORM_FEED}:
            if parsed_arguments.normalize_non_standard_whitespace == "replace":
                output.append(SPACE)
                changes.append(
                    Change(
                        ChangeType.REPLACED_NONSTANDARD_WHITESPACE,
                        line_number,
                        file_content[i],
                        SPACE,
                    ),
                )
            elif parsed_arguments.normalize_non_standard_whitespace == "remove":
                changes.append(
                    Change(
                        ChangeType.REMOVED_NONSTANDARD_WHITESPACE,
                        line_number,
                        file_content[i],
                        "",
                    ),
                )
            else:  # parsed_arguments.normalize_non_standard_whitespace == "ignore"
                output.append(file_content[i])
        else:
            output.append(file_content[i])
            last_non_whitespace = len(output)

        # Move to the next character.
        i += 1

    # Remove trailing whitespace from the last line.
    if (
        parsed_arguments.remove_trailing_whitespace
        and last_end_of_line_including_eol_marker < len(output)
        and last_non_whitespace < len(output)
    ):
        changes.append(Change(ChangeType.REMOVED_TRAILING_WHITESPACE, line_number))
        # Do not remove anything before the beginning of the last line. If the last line
        # consists of only whitespace, the last non-whitespace character is on an earlier line.
        del output[max(last_non_whitespace, last_end_of_line_including_eol_marker) :]

    # If there were any leading empty lines removed, report it.
    if number_of_empty_leading_lines_removed:
        changes.append(Change(ChangeType.REMOVED_LEADING_EMPTY_LINES, 1))

    # Remove trailing empty lines.
    if (
        parsed_arguments.remove_trailing_empty_lines
        and last_end_of_line_including_eol_marker == len(output)
        and last_end_of_non_empty_line_including_eol_marker < len(output)
    ):
        line_number = last_non_empty_line_number + 1
        last_end_of_line_including_eol_marker = last_end_of_non_empty_line_including_eol_marker
        changes.append(Change(ChangeType.REMOVED_TRAILING_EMPTY_LINES, line_number))
        del output[last_end_of_non_empty_line_including_eol_marker:]

    # Add new line marker at the end of the file.
    if (
        parsed_arguments.add_new_line_marker_at_end_of_file
        and last_end_of_line_including_eol_marker < len(output)
    ):
        changes.append(Change(ChangeType.ADDED_NEW_LINE_MARKER_TO_END_OF_FILE, line_number))
        output.extend(output_new_line_marker)
        last_end_of_line_including_eol_marker = len(output)
        line_number += 1

    # Remove new line marker(s) from the end of the file.
    if (
        parsed_arguments.remove_new_line_marker_from_end_of_file
        and last_end_of_line_including_eol_marker == len(output)
        and line_number >= 2
    ):
        line_number = last_non_empty_line_number
        changes.append(Change(ChangeType.REMOVED_NEW_LINE_MARKER_FROM_END_OF_FILE, line_number))
        del output[last_end_of_non_empty_line_excluding_eol_marker:]

    return "".join(output), changes


def reformat_file(
    file_name: str,
    parsed_arguments: argparse.Namespace,
) -> Tuple[bool, Optional[Exception]]:
    """Reformats a file.

    Args:
        file_name: Name of the file to reformat.
        parsed_arguments: Parsed command line arguments.

    Returns:
         A pair that consists of an indicator if the file needs to be changed
         or has been changed, and an optional file error. A file error means
         that the file cannot be read, decoded, or written to.
    """
    file_content, read_error = read_file_content(file_name, parsed_arguments)
    if read_error:
        return False, read_error

    formatted_file_content, file_changes = format_file_content(file_content, parsed_arguments)
    if parsed_arguments.verbose:
        color_print(f"[WHITE]Processing file [BOLD]{file_name}[RESET_ALL] ...", parsed_arguments)

    if parsed_arguments.check_only:
        if file_changes:
            color_print(
                f"[RED][FAIL][RESET_ALL] [BOLD][WHITE]{file_name} [RED]needs to be formatted[RESET_ALL]",
                parsed_arguments,
            )
            for line_change in file_changes:
                color_print("   ", parsed_arguments, end="")
                line_change.color_print(parsed_arguments)
        else:
            if parsed_arguments.verbose:
                color_print(
                    f"[GREEN][OK][RESET_ALL] [WHITE]{file_name} "
                    f"[BLUE]would be left unchanged[RESET_ALL]",
                    parsed_arguments,
                )
        return bool(file_changes), None

    if file_changes:
        write_error = write_file(
            file_name,
            formatted_file_content,
            parsed_arguments,
        )
        if write_error:
            return True, write_error
        color_print(f"[WHITE]Reformatted [BOLD]{file_name}[RESET_ALL]", parsed_arguments)
        for line_change in file_changes:
            color_print("   ", parsed_arguments, end="")
            line_change.color_print(parsed_arguments)
        return True, write_error

    if parsed_arguments.verbose:
        color_print(f"[WHITE]Unchanged [BOLD]{file_name}[RESET_ALL]", parsed_arguments)

    return False, None


def reformat_files(file_names: List[str], parsed_arguments: argparse.Namespace) -> None:
    """Reformats multiple files."""
    color_print(f"Processing {len(file_names)} file(s)...", parsed_arguments)
    num_changed_files = 0
    num_errored_files = 0
    for file_name in file_names:
        needs_change, error = reformat_file(file_name, parsed_arguments)

        # If there was an error (read or write), do not increment the number of changed files.
        if error:
            num_errored_files += 1
        elif needs_change:
            num_changed_files += 1

    if parsed_arguments.check_only:
        message = ""
        if num_changed_files > 0:
            message += f"[BOLD][BLUE]{num_changed_files} file(s) "
            message += "[WHITE]need to be formatted,[RESET_ALL] "
        message += f"[BLUE]{len(file_names) - num_changed_files - num_errored_files} file(s) "
        message += "[WHITE]would be left unchanged.[RESET_ALL]"
        color_print(message, parsed_arguments)
    else:
        message = ""
        if num_changed_files > 0:
            message += f"[BOLD][BLUE]{num_changed_files} file(s) "
            message += "[WHITE]changed,[RESET_ALL] "
        message += f"[BLUE]{len(file_names) - num_changed_files - num_errored_files} file(s) "
        message += "[WHITE]left unchanged.[RESET_ALL]"
        color_print(message, parsed_arguments)

    if num_errored_files > 0:
        message = f"[RED]{num_errored_files} file(s) cannot be processed.[RESET_ALL]"
        color_print(message, parsed_arguments)
        die(2)

    if num_changed_files > 0 and parsed_arguments.check_only:
        die(1)


def find_all_files_recursively(file_or_directory_path: str, follow_symlinks: bool) -> List[str]:
    """Finds files in directories recursively."""
    if (not follow_symlinks) and pathlib.Path(file_or_directory_path).is_symlink():
        return []

    if pathlib.Path(file_or_directory_path).is_file():
        return [file_or_directory_path]

    if pathlib.Path(file_or_directory_path).is_dir():
        return [
            expanded_file_name
            for inner_file in sorted(pathlib.Path(file_or_directory_path).iterdir())
            for expanded_file_name in find_all_files_recursively(str(inner_file), follow_symlinks)
        ]

    # If the user specifies a file that does not exist, let
    # read_file_content() report an error.
    if not pathlib.Path(file_or_directory_path).exists():
        return [file_or_directory_path]

    return []


def is_excluded(file_name: str, exclude_regex: str) -> bool:
    """Determines if a file is excluded by the "--exclude" command line option.

    On Windows, a path can be written with '/' or with '\\'. The regular expression
    is evaluated on both forms of the path, and the file is excluded if either matches.
    On other operating systems, '\\' is not a path separator.
    Also check the path as returned by directory traversal, without a leading './'.

    Args:
        file_name: Path of the file.
        exclude_regex: Regular expression specified by the "--exclude" option.

    Returns:
        True if the file should be excluded, False otherwise.
    """
    posix_path = file_name.replace(os.sep, "/")
    paths = {file_name, posix_path}
    if posix_path.startswith("./"):
        paths.add(str(pathlib.PurePosixPath(posix_path)))
    if os.sep != "/":
        paths.update({path.replace("/", os.sep) for path in paths})
    return any(re.search(exclude_regex, path) for path in paths)


def find_files_to_process(
    file_or_directory_paths: List[str],
    parsed_arguments: argparse.Namespace,
) -> List[str]:
    """Finds files that need to be processed.

    Args:
        file_or_directory_paths: List of paths of files or directories.
        parsed_arguments: Parsed command line arguments.
            The function excludes file paths that match the regular expression specified
            by the "--exclude" command line option. The symbolic links are followed
            only if "--follow-symlinks" is set.

    Returns:
        List of paths of files that need to be processed.
    """
    return [
        expanded_file_name
        for file_or_directory_path in file_or_directory_paths
        for expanded_file_name in find_all_files_recursively(
            file_or_directory_path,
            parsed_arguments.follow_symlinks,
        )
        if not is_excluded(expanded_file_name, parsed_arguments.exclude)
    ]


def parse_command_line() -> argparse.Namespace:
    """Parses command line arguments."""
    parser = argparse.ArgumentParser(
        prog="whitespace-format",
        description="Linter and formatter of whitespace in source code files and text files",
        allow_abbrev=False,
        add_help=True,
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--check-only",
        help=(
            "Do not format files. Only report which files need to be formatted "
            "and what changes need to be made to each file. "
            "If one or more files need to be formatted, "
            "a non-zero exit code is returned."
        ),
        required=False,
        action="store_true",
        default=False,
    )

    # Mutually exclusive group of parameters.
    group1 = parser.add_mutually_exclusive_group()
    group1.add_argument(
        "--verbose",
        help="Print more messages than normally.",
        required=False,
        action="store_true",
        default=False,
    )
    group1.add_argument(
        "--quiet",
        help="Do not print any messages, except for fatal errors.",
        required=False,
        action="store_true",
        default=False,
    )

    parser.add_argument(
        "--color",
        help="Print messages in color.",
        required=False,
        action="store_true",
        default=False,
    )
    parser.add_argument(
        "--follow-symlinks",
        help="Follow symlinks when looking for files. By default this option is turned off.",
        required=False,
        action="store_true",
        default=False,
    )
    parser.add_argument(
        "--exclude",
        help=(
            "Regular expression that specifies which files to exclude. "
            "The regular expression is evaluated on the path of each file. "
            "For example, --exclude='(\\.jpeg|\\.png)$' excludes files "
            "with '.jpeg' or '.png' extension. As another example, "
            "--exclude='^tmp/' excludes all files in the 'tmp/' directory and "
            "its subdirectories, however, files in 'data/tmp/' will not be excluded. "
            "For example, '^tmp/' also matches './tmp/file.txt'. "
            "On Windows, '/' in the regular expression matches both '/' and '\\' in the path."
        ),
        required=False,
        type=str,
        default=UNMATCHABLE_REGEX,
    )
    parser.add_argument(
        "--encoding",
        help=(
            "Text encoding for both reading and writing files. Default encoding is utf-8. "
            "The list of supported encodings can be found at "
            "https://docs.python.org/3/library/codecs.html#standard-encodings"
        ),
        required=False,
        default="utf-8",
        type=str,
    )
    parser.add_argument(
        "--new-line-marker",
        help=(
            "Specifies what new line marker to use in the formatted output file. "
            "auto: Use new line marker that is the most common in each individual file. "
            "If no new line marker is present in the file, Linux '\\n' is used. "
            "linux: Use Linux new line marker '\\n'. "
            "mac: Use Mac new line marker '\\r'. "
            "windows: Use Windows new line marker '\\r\\n'."
        ),
        required=False,
        type=str,
        choices=["auto", "linux", "mac", "windows"],
        default="auto",
    )
    parser.add_argument(
        "--normalize-new-line-markers",
        help=(
            "Make new line markers consistent in each file "
            "by replacing '\\r\\n', '\\n', and `\\r` with a consistent new line marker. "
            "The new line marker in the output is specified by --new-line-marker option. "
            "This option works even if the input contains an arbitrary mix of new line markers "
            "'\\r\\n', '\\n', '\\r' even within the same input file."
        ),
        required=False,
        default=False,
        action="store_true",
    )

    # Mutually exclusive group of parameters.
    group2 = parser.add_mutually_exclusive_group()
    group2.add_argument(
        "--add-new-line-marker-at-end-of-file",
        help="Add new line marker at the end of each file if it is missing.",
        required=False,
        default=False,
        action="store_true",
    )
    group2.add_argument(
        "--remove-new-line-marker-from-end-of-file",
        help=(
            "Remove all new line marker(s) from the end of each file. "
            "Due to idempotence, all empty lines at the end of the file are removed. "
            "In other words, --remove-new-line-marker-from-end-of-file implies "
            "--remove-trailing-empty-lines option. "
            "The option --remove-new-line-marker-from-end-of-file conflicts "
            "with --add-new-line-marker-at-end-of-file option."
        ),
        required=False,
        default=False,
        action="store_true",
    )

    parser.add_argument(
        "--remove-trailing-whitespace",
        help="Remove whitespace at the end of each line.",
        required=False,
        default=False,
        action="store_true",
    )
    parser.add_argument(
        "--remove-leading-empty-lines",
        help="Remove empty lines at the beginning of each file.",
        required=False,
        default=False,
        action="store_true",
    )
    parser.add_argument(
        "--remove-trailing-empty-lines",
        help=(
            "Remove empty lines at the end of each file. "
            "If --remove-new-line-marker-from-end-of-file is used, "
            "--remove-trailing-empty-lines is used as well; "
            "otherwise the behavior would not be idempotent."
        ),
        required=False,
        default=False,
        action="store_true",
    )
    parser.add_argument(
        "--normalize-empty-files",
        help=(
            "Replace files of zero length. "
            "ignore: Leave empty files unchanged. "
            "empty: Same as ignore. "
            "one-line: Replace each empty file with a single empty line with an end of line marker. "
            "If --normalize-whitespace-only-files is set to 'empty', "
            "the same value is used for --normalize-empty-files."
        ),
        required=False,
        default="ignore",
        choices=["ignore", "empty", "one-line"],
    )
    parser.add_argument(
        "--normalize-whitespace-only-files",
        help=(
            "Replace files consisting of whitespace only. "
            "ignore: Leave whitespace files unchanged. "
            "empty: Replace each whitespace file with an empty file. "
            "one-line: Replace each whitespace file with a single empty line with an end of line marker. "
            "If --normalize-whitespace-only-files is set to 'empty', "
            "the same value is used for --normalize-empty-files."
        ),
        required=False,
        default="ignore",
        choices=["ignore", "empty", "one-line"],
    )
    parser.add_argument(
        "--replace-tabs-with-spaces",
        help=(
            "Remove tabs or replace them with spaces. "
            "The value of the parameter specifies the number of spaces to use. "
            "If the value is positive, tabs are replaced. "
            "If the parameter is zero, tabs are removed. "
            "If the parameter is negative, tabs are left unchanged."
        ),
        required=False,
        default=-1,
        type=int,
    )
    parser.add_argument(
        "--normalize-non-standard-whitespace",
        help=(
            "Replace or remove non-standard whitespace characters '\\v' and '\\f' in each file. "
            "ignore: Leave '\\v' and '\\f' as is. "
            "remove: Remove all occurrences of '\\v' and '\\f'. "
            "replace: Replace each occurrence of '\\v' and '\\f' with a single space."
        ),
        required=False,
        default="ignore",
        type=str,
        choices=["ignore", "remove", "replace"],
    )
    parser.add_argument(
        "input_files_or_directories",
        help=(
            "List of input files or directories. "
            "Directories are recursively searched for files. "
            "Files can be excluded with --exclude option. "
            "By default symbolic links are ignored. "
            "Use --follow-symlinks option to enable them."
        ),
        nargs="+",
        default=[],
        type=str,
    )

    parsed_arguments = parser.parse_args()

    if not is_valid_encoding(parsed_arguments.encoding):
        parser.error(f"argument --encoding: invalid encoding: {parsed_arguments.encoding!r}")

    # Fix command line arguments.
    if parsed_arguments.normalize_whitespace_only_files == "empty":
        parsed_arguments.normalize_empty_files = parsed_arguments.normalize_whitespace_only_files

    if parsed_arguments.remove_new_line_marker_from_end_of_file:
        parsed_arguments.remove_trailing_empty_lines = True

    return parsed_arguments


def main() -> None:
    """Formats white space in text files."""
    parsed_arguments = parse_command_line()
    file_names = find_files_to_process(
        parsed_arguments.input_files_or_directories,
        parsed_arguments,
    )
    reformat_files(file_names, parsed_arguments)


if __name__ == "__main__":
    main()
