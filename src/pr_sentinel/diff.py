"""Parser for unified diffs as produced by `git diff`.

The diff is untrusted data. Inside a hunk the parser is driven by the counters of the
`@@ -a,b +c,d @@` header: it reads exactly b old lines and d new lines, so an added line whose
text looks like a file header (`+++ b/x`) is still read as an added line.
"""

import re
from dataclasses import dataclass
from enum import StrEnum

from pr_sentinel.errors import DiffParseError

# A missing count means 1, as in the unified format (`@@ -3 +3 @@`).
_HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_FILE_HEADER = "diff --git "
_DEV_NULL = "/dev/null"


class LineKind(StrEnum):
    ADDED = "added"
    CONTEXT = "context"


@dataclass(frozen=True, slots=True)
class DiffLine:
    """A line of the new version of the file. Deleted lines are not kept."""

    number: int
    kind: LineKind
    text: str


@dataclass(frozen=True, slots=True)
class Hunk:
    header: str
    lines: tuple[DiffLine, ...]


@dataclass(frozen=True, slots=True)
class FileDiff:
    path: str
    hunks: tuple[Hunk, ...] = ()
    is_binary: bool = False
    is_deleted: bool = False

    def commentable_lines(self) -> frozenset[int]:
        """Line numbers of the new version that appear in the diff."""
        return frozenset(line.number for hunk in self.hunks for line in hunk.lines)

    def excerpt(self, line: int, radius: int = 3) -> str:
        """The diff lines around `line`, one `number: text` per line; empty if `line` is absent."""
        if line not in self.commentable_lines():
            return ""
        return "\n".join(
            f"{diff_line.number}: {diff_line.text}"
            for hunk in self.hunks
            for diff_line in hunk.lines
            if abs(diff_line.number - line) <= radius
        )


def parse_diff(text: str) -> list[FileDiff]:
    """Parse a whole `git diff` output. Text before the first file header is ignored."""
    lines = text.splitlines()
    files: list[FileDiff] = []
    index = 0
    while index < len(lines):
        if lines[index].startswith(_FILE_HEADER):
            file_diff, index = _parse_file(lines, index)
            files.append(file_diff)
        else:
            index += 1
    return files


def _parse_file(lines: list[str], start: int) -> tuple[FileDiff, int]:
    """Parse one file from its `diff --git` line; return it and the index of the next line."""
    # Fallback for diffs without ---/+++ lines (binary files, mode changes).
    git_path = lines[start][len(_FILE_HEADER) :].rpartition(" b/")[2]
    old_path: str | None = None
    new_path: str | None = None
    is_binary = False
    is_deleted = False
    hunks: list[Hunk] = []

    index = start + 1
    while index < len(lines) and not lines[index].startswith(_FILE_HEADER):
        line = lines[index]
        if line.startswith("@@"):
            hunk, index = _parse_hunk(lines, index)
            hunks.append(hunk)
            continue
        if line.startswith("--- "):
            old_path = _strip_prefix(line[4:], "a/")
        elif line.startswith("+++ "):
            new_path = _strip_prefix(line[4:], "b/")
        elif line.startswith("deleted file mode"):
            is_deleted = True
        elif line.startswith("Binary files "):
            is_binary = True
        index += 1

    if new_path == _DEV_NULL:
        is_deleted = True
    if new_path is not None and new_path != _DEV_NULL:
        path = new_path
    elif old_path is not None and old_path != _DEV_NULL:
        path = old_path
    else:
        path = git_path
    return FileDiff(path, tuple(hunks), is_binary, is_deleted), index


def _strip_prefix(path: str, prefix: str) -> str:
    return path.removeprefix(prefix) if path != _DEV_NULL else path


def _parse_hunk(lines: list[str], start: int) -> tuple[Hunk, int]:
    """Parse one hunk from its `@@` header; return it and the index of the next line."""
    header = lines[start]
    match = _HUNK_HEADER.match(header)
    if match is None:
        raise DiffParseError(f"malformed hunk header at diff line {start + 1}")
    old_left = int(match[2] or "1")
    new_number = int(match[3])
    new_left = int(match[4] or "1")

    diff_lines: list[DiffLine] = []
    index = start + 1
    while old_left > 0 or new_left > 0:
        if index >= len(lines):
            raise DiffParseError(f"truncated hunk starting at diff line {start + 1}")
        line = lines[index]
        index += 1
        marker, text = line[:1], line[1:]
        if marker == "\\":
            continue
        if marker == "+":
            diff_lines.append(DiffLine(new_number, LineKind.ADDED, text))
            new_number += 1
            new_left -= 1
        elif marker == "-":
            old_left -= 1
        else:
            # " " is a context line; "" is one whose trailing space was stripped by a tool.
            if marker not in (" ", ""):
                raise DiffParseError(f"unexpected line in hunk at diff line {index}")
            diff_lines.append(DiffLine(new_number, LineKind.CONTEXT, text))
            new_number += 1
            old_left -= 1
            new_left -= 1
        if old_left < 0 or new_left < 0:
            raise DiffParseError(f"hunk longer than its header at diff line {index}")

    # "\ No newline at end of file" may follow the last line of the hunk.
    while index < len(lines) and lines[index].startswith("\\"):
        index += 1
    return Hunk(header, tuple(diff_lines)), index
