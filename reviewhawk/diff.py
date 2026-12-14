"""Unified diff parser.

Parses the output of ``git diff`` / ``git format-patch`` style unified
diffs into structured objects: files, hunks, and individual added or
removed lines with their line numbers in the old/new file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_DIFF_GIT_RE = re.compile(r"^diff --git a/(.*) b/(.*)$")


@dataclass
class LineChange:
    """A single added or removed line."""

    kind: str  # "add" or "remove"
    content: str
    new_lineno: int | None = None
    old_lineno: int | None = None


@dataclass
class Hunk:
    """One ``@@ ... @@`` section of a file diff."""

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
        """Best display path for this file."""
        return self.new_path or self.old_path or "<unknown>"

    @property
    def added_lines(self) -> list[LineChange]:
        return [c for h in self.hunks for c in h.changes if c.kind == "add"]

    @property
    def removed_lines(self) -> list[LineChange]:
        return [c for h in self.hunks for c in h.changes if c.kind == "remove"]

    @property
    def additions(self) -> int:
        return len(self.added_lines)

    @property
    def deletions(self) -> int:
        return len(self.removed_lines)


def _strip_prefix(path: str) -> str | None:
    path = path.strip().strip('"')
    if path == "/dev/null":
        return None
    if path.startswith(("a/", "b/")):
        return path[2:]
    return path


def parse_unified_diff(text: str) -> list[FileDiff]:
    """Parse unified diff *text* into a list of :class:`FileDiff`."""
    files: list[FileDiff] = []
    current: FileDiff | None = None
    hunk: Hunk | None = None
    old_lineno = new_lineno = 0

    for raw in text.splitlines():
        line = raw.rstrip("\n")
        git_match = _DIFF_GIT_RE.match(line)
        if git_match:
            current = FileDiff(
                old_path=_strip_prefix("a/" + git_match.group(1)),
                new_path=_strip_prefix("b/" + git_match.group(2)),
            )
            files.append(current)
            hunk = None
            continue

        if current is None:
            # Tolerate diffs without "diff --git" headers (plain `diff -u`).
            if line.startswith("--- "):
                current = FileDiff(old_path=_strip_prefix(line[4:]), new_path=None)
                files.append(current)
            continue

        if line.startswith("new file mode"):
            current.is_new = True
            current.old_path = None
        elif line.startswith("deleted file mode"):
            current.is_deleted = True
            current.new_path = None
        elif line.startswith("rename from "):
            current.is_rename = True
            current.old_path = line[len("rename from "):].strip()
        elif line.startswith("rename to "):
            current.is_rename = True
            current.new_path = line[len("rename to "):].strip()
        elif line.startswith("Binary files ") or line.startswith("GIT binary patch"):
            current.is_binary = True
        elif line.startswith("--- "):
            path = _strip_prefix(line[4:])
            if path is None:
                current.is_new = True
            current.old_path = path
        elif line.startswith("+++ "):
            path = _strip_prefix(line[4:])
            if path is None:
                current.is_deleted = True
            current.new_path = path
        else:
            hunk_match = _HUNK_RE.match(line)
            if hunk_match:
                hunk = Hunk(
                    old_start=int(hunk_match.group(1)),
                    old_count=int(hunk_match.group(2) or 1),
                    new_start=int(hunk_match.group(3)),
                    new_count=int(hunk_match.group(4) or 1),
                )
                current.hunks.append(hunk)
                old_lineno = hunk.old_start
                new_lineno = hunk.new_start
            elif hunk is not None and line.startswith("+"):
                hunk.changes.append(
                    LineChange("add", line[1:], new_lineno=new_lineno)
                )
                new_lineno += 1
            elif hunk is not None and line.startswith("-"):
                hunk.changes.append(
                    LineChange("remove", line[1:], old_lineno=old_lineno)
                )
                old_lineno += 1
            elif hunk is not None and (line.startswith(" ") or line == ""):
                old_lineno += 1
                new_lineno += 1
            # "\ No newline at end of file" and other metadata: ignore.

    for f in files:
        if f.old_path and f.new_path and f.old_path != f.new_path:
            f.is_rename = True
    return files
