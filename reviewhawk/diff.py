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


class DiffError(ValueError):
    """An unsupported patch structure that must not be treated as a clean review."""


def _lines(text: str) -> Iterator[str]:
    # str.splitlines() treats form feeds and Unicode separators as line breaks.
    # A cursor avoids holding a second copy of every record for the whole parse.
    start = 0
    while (end := text.find("\n", start)) >= 0:
        yield text[start:end].removesuffix("\r")
        start = end + 1
    if start < len(text):
        yield text[start:].removesuffix("\r")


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
        """Display the post-change path, falling back to the deleted file's path."""
        return self.new_path or self.old_path or "<unknown>"

    def iter_added_lines(self) -> Iterator[LineChange]:
        """Stream added lines in file order without a temporary list."""
        return (c for h in self.hunks for c in h.changes if c.kind == "add")

    @property
    def added_lines(self) -> list[LineChange]:
        """Return all additions with their new line numbers."""
        return list(self.iter_added_lines())

    @property
    def removed_lines(self) -> list[LineChange]:
        """Return all deletions with their original line numbers."""
        return [c for h in self.hunks for c in h.changes if c.kind == "remove"]

    @property
    def changes(self) -> int:
        """Total churn, without allocating lists or scanning individual edits."""
        return sum(len(h.changes) for h in self.hunks)

    @property
    def additions(self) -> int:
        """Count added lines across all hunks."""
        return sum(c.kind == "add" for h in self.hunks for c in h.changes)

    @property
    def deletions(self) -> int:
        """Count removed lines across all hunks."""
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


@dataclass(slots=True)
class _HunkReader:
    """Consume edits until both ranges end or the next hunk or file starts."""

    hunk: Hunk
    old: int
    new: int

    def consume(self, line: str) -> bool:
        """Inside a hunk even '--- ' and '+++ ' are ordinary edits."""
        if (
            self.old >= self.hunk.old_start + self.hunk.old_count
            and self.new >= self.hunk.new_start + self.hunk.new_count
        ):
            return False
        if line.startswith("+"):
            self.hunk.changes.append(LineChange("add", line[1:], new_lineno=self.new))
            self.new += 1
        elif line.startswith("-"):
            self.hunk.changes.append(LineChange("remove", line[1:], old_lineno=self.old))
            self.old += 1
        elif not line or line.startswith(" "):
            self.old += 1
            self.new += 1
        elif not line.startswith("\\"):  # Ignore "No newline at end of file".
            return False
        return True


def _metadata(file: FileDiff, line: str) -> None:
    if line.startswith("+++ "):
        file.new_path = _header_path(line[4:])
        file.is_deleted = file.new_path is None
    elif line.startswith("new file mode"):
        file.is_new = True
        file.old_path = None
    elif line.startswith("deleted file mode"):
        file.is_deleted = True
        file.new_path = None
    elif line.startswith(("rename from ", "copy from ")):
        file.is_new = line.startswith("copy ")
        file.old_path = _unquote(line.split(" ", 2)[2])
    elif line.startswith(("rename to ", "copy to ")):
        file.new_path = _unquote(line.split(" ", 2)[2])
    elif line.startswith(("Binary files ", "GIT binary patch")):
        file.is_binary = True
    elif line.startswith("@@"):
        raise DiffError("invalid or unsupported unified diff hunk")


def parse_unified_diff(text: str) -> list[FileDiff]:
    """Group file headers and hunks, tolerating preambles and partial patches."""
    files: list[FileDiff] = []
    current: FileDiff | None = None
    reader: _HunkReader | None = None
    seen_header = False

    for line in _lines(text):
        if reader is not None and reader.consume(line):
            continue
        reader = None

        if line.startswith(("diff --cc ", "diff --combined ")):
            raise DiffError("combined merge diff unsupported, supply a two-way unified diff")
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
        elif match := _HUNK_RE.match(line):
            old, new = int(match[1]), int(match[3])
            hunk = Hunk(old, int(match[2] or 1), new, int(match[4] or 1))
            current.hunks.append(hunk)
            reader = _HunkReader(hunk, old, new)
        else:
            _metadata(current, line)

    for file in files:
        if not file.is_new and file.old_path and file.new_path and file.old_path != file.new_path:
            file.is_rename = True
    return files
