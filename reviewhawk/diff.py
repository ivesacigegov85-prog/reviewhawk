"""Parse Git and plain unified diffs without executing code from the patch."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

# Keep malformed ranges out of int(), including unbounded digit strings.
_HUNK_RE = re.compile(
    r"^@@ -([0-9]{1,10})(?:,([0-9]{1,10}))? \+([0-9]{1,10})(?:,([0-9]{1,10}))? @@"
)
_GIT_PATHS = re.compile(r'^("a/(?:[^"\\]|\\.)*"|a/.*?) ("b/.*"|b/.*)$')
_ESCAPE = re.compile(rb'\\([0-3][0-7]{2}|[abfnrtv"\\])')
_ESCAPES = dict(zip(b'abfnrtv"\\', b'\a\b\f\n\r\t\v"\\', strict=True))


@dataclass(slots=True)
class LineChange:
    """A single added or removed line."""

    kind: str
    content: str
    new_lineno: int | None = None
    old_lineno: int | None = None


@dataclass
class Hunk:
    """One unified diff section with ranges in the old and new file."""

    old_start: int
    old_count: int
    new_start: int
    new_count: int
    changes: list[LineChange] = field(default_factory=list)


@dataclass
class FileDiff:
    """All changes to a single file."""

    old_path: str | None
    new_path: str | None
    hunks: list[Hunk] = field(default_factory=list)
    is_binary: bool = False
    is_new: bool = False
    is_deleted: bool = False
    is_rename: bool = False

    @property
    def path(self) -> str:
        return self.new_path or self.old_path or "<unknown>"

    def iter_added_lines(self) -> Iterator[LineChange]:
        return (c for h in self.hunks for c in h.changes if c.kind == "add")

    @property
    def added_lines(self) -> list[LineChange]:
        return list(self.iter_added_lines())

    @property
    def removed_lines(self) -> list[LineChange]:
        return [c for h in self.hunks for c in h.changes if c.kind == "remove"]

    @property
    def changes(self) -> int:
        """Total churn, without allocating lists or scanning individual edits."""
        return sum(len(h.changes) for h in self.hunks)

    @property
    def additions(self) -> int:
        return sum(c.kind == "add" for h in self.hunks for c in h.changes)

    @property
    def deletions(self) -> int:
        return self.changes - self.additions


def _unescape(match: re.Match[bytes]) -> bytes:
    value = match[1]
    return bytes([int(value, 8) if len(value) == 3 else _ESCAPES[value[0]]])


def _unquote(path: str) -> str:
    # Git quotes non-ASCII bytes as octal, not Unicode code points.
    if path.startswith('"') and path.endswith('"'):
        return _ESCAPE.sub(_unescape, path[1:-1].encode()).decode("utf-8", errors="replace")
    return path


def _header_path(raw: str) -> str | None:
    path = _unquote(raw.partition("\t")[0])
    if path == "/dev/null":
        return None
    return path[2:] if path.startswith(("a/", "b/")) else path


def _git_file(paths: str) -> FileDiff | None:
    # A space followed by "b/" may be part of the filename. For equal paths
    # the delimiter is exactly in the middle, even in mode-only diffs.
    mid = len(paths) // 2
    if (
        paths.startswith("a/")
        and paths[mid : mid + 3] == " b/"
        and paths[2:mid] == paths[mid + 3 :]
    ):
        return FileDiff(paths[2:mid], paths[2:mid])
    match = _GIT_PATHS.match(paths)
    if match:
        return FileDiff(_header_path(match[1]), _header_path(match[2]))
    return None


def parse_unified_diff(text: str) -> list[FileDiff]:
    """Group file headers and hunks, tolerating preambles and partial patches."""
    files: list[FileDiff] = []
    current: FileDiff | None = None
    hunk: Hunk | None = None
    old = new = 0
    seen_header = False

    # Only LF and CRLF delimit records. str.splitlines() also splits source
    # text at form feeds and Unicode line separators.
    for raw in text.split("\n"):
        line = raw.removesuffix("\r")
        if hunk is not None:
            # While inside a hunk, even '--- ' and '+++ ' are ordinary edits.
            if line.startswith("+"):
                hunk.changes.append(LineChange("add", line[1:], new_lineno=new))
                new += 1
            elif line.startswith("-"):
                hunk.changes.append(LineChange("remove", line[1:], old_lineno=old))
                old += 1
            elif not line or line.startswith(" "):
                old += 1
                new += 1
            elif line.startswith("\\"):
                continue  # No newline at end of file.
            else:
                hunk = None  # Next hunk or file, even if the last one was truncated.
            if hunk is not None:
                if (
                    old >= hunk.old_start + hunk.old_count
                    and new >= hunk.new_start + hunk.new_count
                ):
                    hunk = None
                continue

        if line.startswith("diff --git "):
            current = _git_file(line[11:])
            if current is not None:
                files.append(current)
            seen_header = False
        elif line.startswith("--- "):
            if current is None or seen_header:
                current = FileDiff(None, None)
                files.append(current)
            seen_header = True
            current.old_path = _header_path(line[4:])
            current.is_new |= current.old_path is None
        elif current is None:
            continue
        elif line.startswith("+++ "):
            current.new_path = _header_path(line[4:])
            current.is_deleted = current.new_path is None
        elif line.startswith("new file mode"):
            current.is_new = True
            current.old_path = None
        elif line.startswith("deleted file mode"):
            current.is_deleted = True
            current.new_path = None
        elif line.startswith(("rename from ", "copy from ")):
            current.is_new = line.startswith("copy ")
            current.old_path = _unquote(line.split(" ", 2)[2])
        elif line.startswith(("rename to ", "copy to ")):
            current.new_path = _unquote(line.split(" ", 2)[2])
        elif line.startswith(("Binary files ", "GIT binary patch")):
            current.is_binary = True
        elif match := _HUNK_RE.match(line):
            old, new = int(match[1]), int(match[3])
            hunk = Hunk(old, int(match[2] or 1), new, int(match[4] or 1))
            current.hunks.append(hunk)

    for file in files:
        if not file.is_new and file.old_path and file.new_path and file.old_path != file.new_path:
            file.is_rename = True
    return files
