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


@dataclass
class Finding:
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
_SECRET_PATTERNS = [
    (
        re.compile(
            r"""(?i)\b(api[_-]?key|secret|password|passwd|access[_-]?token|auth[_-]?token|token)\b\s*[:=]\s*['"][^'"]{8,}['"]"""
        ),
        "hardcoded credential assignment",
    ),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "possible API key (sk-…)"),
    (re.compile(r"\bghp_[A-Za-z0-9]{30,}\b"), "possible GitHub token"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "possible AWS access key id"),
    (re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"), "private key material"),
]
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
_PLACEHOLDER_RE = re.compile(
    r"(?i)(example|placeholder|your[_-]|xxxx|changeme|dummy|sample|test[_-]?key)"
)


def is_test_path(path: str) -> bool:
    p = path.lower()
    name = p.rsplit("/", 1)[-1]
    return (
        "/tests/" in p
        or p.startswith("tests/")
        or "/test/" in p
        or name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
        or name.endswith("_test.go")
    )


def is_source_path(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    dot = name.rfind(".")
    return dot > 0 and name[dot:] in _SOURCE_EXTS and not is_test_path(path)


def run_checks(files: list[FileDiff], config: Config) -> list[Finding]:
    """Run all enabled heuristic checks and return findings."""
    findings: list[Finding] = []
    active = [f for f in files if not config.is_ignored(f.path)]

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
        for change in f.added_lines:
            text = change.content
            if config.check_enabled("todo-marker"):
                m = _MARKER_RE.search(text)
                if m:
                    findings.append(
                        Finding(
                            "todo-marker",
                            "info",
                            f.path,
                            f"New {m.group(1)} marker added.",
                            change.new_lineno,
                        )
                    )
            if config.check_enabled("debug-print"):
                for pattern, label in _DEBUG_PATTERNS:
                    if pattern.search(text):
                        findings.append(
                            Finding(
                                "debug-print",
                                "warning",
                                f.path,
                                f"Possible debug output left in: {label}.",
                                change.new_lineno,
                            )
                        )
                        break
            if config.check_enabled("possible-secret"):
                for pattern, label in _SECRET_PATTERNS:
                    if pattern.search(text) and not _PLACEHOLDER_RE.search(text):
                        findings.append(
                            Finding(
                                "possible-secret",
                                "error",
                                f.path,
                                f"Possible hardcoded secret ({label}). "
                                "Value redacted; rotate it if real and move it "
                                "to an environment variable or secret store.",
                                change.new_lineno,
                            )
                        )
                        break
            if config.check_enabled("long-line") and len(text) > config.max_line_length:
                findings.append(
                    Finding(
                        "long-line",
                        "info",
                        f.path,
                        f"Line is {len(text)} chars (limit {config.max_line_length}).",
                        change.new_lineno,
                    )
                )

    total_changed = sum(f.additions + f.deletions for f in active)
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
    tests_changed = [f for f in active if is_test_path(f.path)]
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
