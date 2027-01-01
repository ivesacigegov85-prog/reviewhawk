"""Heuristic review checks over added lines and PR shape.

Every check produces :class:`Finding` objects. Secret detection reports
only the location and pattern type — the matched value is never copied
into a finding, report, or log.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .config import Config
from .diff import FileDiff

SEVERITIES = ("info", "warning", "error")


@dataclass(slots=True)
class Finding:
    """One check result, optionally located on a line in the new file."""

    check_id: str
    severity: str  # one of SEVERITIES
    path: str
    message: str
    line: int | None = None


_MARKER_RE = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
_DEBUG_PATTERNS = [
    (re.compile(r"^\s*print\s*\("), "print() call"),
    (re.compile(r"\bconsole\.(log|debug|trace)\s*\("), "console.log"),
    (re.compile(r"^\s*debugger\s*;?\s*$"), "debugger statement"),
    (re.compile(r"\bpdb\.set_trace\s*\("), "pdb.set_trace()"),
    (re.compile(r"\bbreakpoint\s*\(\s*\)"), "breakpoint()"),
]
_ASSIGNMENT = re.compile(
    r"""(?i)(?P<key_quote>['"]?)\b"""
    r"""(?:api[_-]?key|secret|password|passwd|access[_-]?token|auth[_-]?token|token)\b"""
    r"""(?P=key_quote)\s*[:=]\s*(?P<quote>['"])(?P<value>[^'"\r\n]{8,})(?P=quote)"""
)
_PLACEHOLDER = re.compile(
    r"(?i)^(?:example|placeholder|your[_-]|xxxx|changeme|dummy|sample|test[_-]?key|\$\{)"
)
# Fast literal checks let ordinary lines skip these regex searches.
_SECRET_PATTERNS = (
    ("sk-", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "possible API key (sk-…)"),
    ("gh", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{30,}\b"), "possible GitHub token"),
    ("github_pat_", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b"), "possible GitHub token"),
    ("AKIA", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "possible AWS access key id"),
    (
        "-----BEGIN",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
        "private key material",
    ),
)
_SOURCE_EXTS = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".go",
    ".rs",
    ".java",
    ".c",
    ".cc",
    ".cpp",
    ".h",
    ".rb",
    ".php",
    ".swift",
    ".kt",
}


def secret_kind(text: str) -> str | None:
    """Classify suspicious values without returning the value itself."""
    if '"' in text or "'" in text:
        for match in _ASSIGNMENT.finditer(text):
            if not _PLACEHOLDER.match(match["value"]):
                return "hardcoded credential assignment"
    for prefix, pattern, kind in _SECRET_PATTERNS:
        if prefix in text and pattern.search(text):
            return kind
    return None


def _debug_kind(text: str) -> str | None:
    if text.lstrip().startswith(("#", "//")):
        return None
    if "(" in text or "debugger" in text:
        for pattern, label in _DEBUG_PATTERNS:
            if pattern.search(text):
                return label
    return None


def is_test_path(path: str) -> bool:
    """Recognize test directories and conventional unit test filenames."""
    p = "/" + path.lower()
    name = p.rsplit("/", 1)[-1]
    return (
        "/tests/" in p
        or "/__tests__/" in p
        or "/test/" in p
        or name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
        or name.endswith("_test.go")
    )


def is_source_path(path: str) -> bool:
    """Identify a source file outside common test locations."""
    name = path.rsplit("/", 1)[-1]
    dot = name.rfind(".")
    return dot > 0 and name[dot:].lower() in _SOURCE_EXTS and not is_test_path(path)


def _file_findings(active: list[FileDiff], config: Config) -> list[Finding]:
    """Check file metadata and added lines in diff order."""
    findings: list[Finding] = []
    markers = config.check_enabled("todo-marker")
    debug = config.check_enabled("debug-print")
    secrets = config.check_enabled("possible-secret")
    long_lines = config.check_enabled("long-line")

    for f in active:
        if f.is_binary:
            if config.check_enabled("binary-file"):
                findings.append(
                    Finding(
                        "binary-file",
                        "info",
                        f.path,
                        "Binary file changed; reviewers cannot diff it.",
                    )
                )
            continue
        for change in f.iter_added_lines():
            text, line = change.content, change.new_lineno
            if markers and (marker := _MARKER_RE.search(text)):
                findings.append(
                    Finding("todo-marker", "info", f.path, f"New {marker[1]} marker added.", line)
                )
            if debug and (label := _debug_kind(text)):
                findings.append(
                    Finding(
                        "debug-print",
                        "warning",
                        f.path,
                        f"Possible debug output left in: {label}.",
                        line,
                    )
                )
            if secrets and (kind := secret_kind(text)):
                findings.append(
                    Finding(
                        "possible-secret",
                        "error",
                        f.path,
                        f"Possible hardcoded secret ({kind}). "
                        "Value redacted; rotate it if real and move it "
                        "to an environment variable or secret store.",
                        line,
                    )
                )
            if long_lines and len(text) > config.max_line_length:
                findings.append(
                    Finding(
                        "long-line",
                        "info",
                        f.path,
                        f"Line is {len(text)} chars (limit {config.max_line_length}).",
                        line,
                    )
                )

    return findings


def run_checks(files: list[FileDiff], config: Config) -> list[Finding]:
    """Check visible files first, then evaluate change volume and test coverage signals."""
    active = [f for f in files if not config.is_ignored(f.path)]
    findings = _file_findings(active, config)
    total_changed = sum(f.changes for f in active)
    if config.check_enabled("large-pr") and total_changed > config.large_pr_lines:
        findings.append(
            Finding(
                "large-pr",
                "warning",
                "<pull request>",
                f"PR changes {total_changed} lines "
                f"(threshold {config.large_pr_lines}); consider splitting it.",
            )
        )

    source_changed = [f for f in active if is_source_path(f.path) and not f.is_deleted]
    tests_changed = any(not f.is_deleted and is_test_path(f.path) and f.changes for f in active)
    if config.check_enabled("missing-tests") and source_changed and not tests_changed:
        names = ", ".join(f.path for f in source_changed[:5])
        findings.append(
            Finding(
                "missing-tests",
                "warning",
                "<pull request>",
                f"Source files changed without any test changes: {names}",
            )
        )

    if config.check_enabled("deleted-tests"):
        for f in active:
            if f.is_deleted and is_test_path(f.path):
                findings.append(
                    Finding(
                        "deleted-tests",
                        "error",
                        f.path,
                        "Test file deleted; make sure coverage is replaced.",
                    )
                )
    return findings
