"""Report rendering for local use, GitHub comments and JSON consumers."""

from __future__ import annotations

import json
import re
from dataclasses import asdict

from .ai import AIReview
from .checks import SEVERITIES, Finding
from .diff import FileDiff
from .scoring import RiskScore

_RISK_ICON = {"low": "🟢", "medium": "🟡", "high": "🔴"}
_SEVERITY_ICON = {"info": "ℹ️", "warning": "⚠️", "error": "🚨"}
_CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]")
_INLINE_SPECIALS = re.compile(r"([\\`*{}\[\]<>@|~!])")
_COMMENT_BYTES = 60_000  # Leave room for a bot marker.


def _visible(text: str) -> str:
    return _CONTROLS.sub(lambda match: ascii(match[0])[1:-1], text)


def _code(value: str) -> str:
    """Use a code span longer than any run of backticks in this value."""
    value = _visible(value)
    if "`" in value:
        fence = "`" * (1 + max(map(len, re.findall("`+", value))))
        return f"{fence} {value} {fence}"
    return f"`{value}`"


def _file_data(file: FileDiff) -> dict[str, object]:
    added = file.additions
    return {
        "path": file.path,
        "additions": added,
        "deletions": file.changes - added,
        "binary": file.is_binary,
        "new": file.is_new,
        "deleted": file.is_deleted,
        "rename": file.is_rename,
    }


def build_report_data(
    files: list[FileDiff],
    findings: list[Finding],
    score: RiskScore,
    labels: list[str],
    ai: AIReview,
) -> dict[str, object]:
    """Build a serializable review with file scores but no raw source lines."""
    return {
        "risk": asdict(score),
        "labels": labels,
        "files": [_file_data(file) for file in files],
        "findings": [
            {
                "check_id": f.check_id,
                "severity": f.severity,
                "path": f.path,
                "message": f.message,
                "line": f.line,
            }
            for f in findings
        ],
        "ai_review": ai.text,
        "ai_note": ai.note,
    }


def render_json(
    files: list[FileDiff],
    findings: list[Finding],
    score: RiskScore,
    labels: list[str],
    ai: AIReview,
) -> str:
    """Return the full structured report, preserving Unicode text."""
    return json.dumps(
        build_report_data(files, findings, score, labels, ai), indent=2, ensure_ascii=False
    )


def _finding_row(finding: Finding) -> str:
    where = _code(finding.path)
    if finding.line is not None:
        where += f" line {finding.line}"
    # PR-wide messages may contain contributor-supplied filenames.
    message = _INLINE_SPECIALS.sub(r"\\\1", _visible(finding.message))
    return f"- {_SEVERITY_ICON[finding.severity]} **{finding.check_id}** {where}: {message}"


def _summary(files: list[FileDiff], score: RiskScore) -> str:
    total_add = sum(f.additions for f in files)
    total_del = sum(f.changes for f in files) - total_add
    return (
        "## 🦅 ReviewHawk report\n\n"
        f"**Risk:** {_RISK_ICON[score.level]} {score.level} ({score.points} points)\n"
        f"**Files changed:** {len(files)} (+{total_add} / -{total_del})\n\n"
        "Risk points accumulate with no upper limit. Low 0–19 · medium 20–49 · high 50+."
    )


def render_comment(
    files: list[FileDiff],
    findings: list[Finding],
    score: RiskScore,
    labels: list[str],
    ai: AIReview,
) -> str:
    """Fit whole rows, preferring errors to a long list of minor warnings."""
    report = render_markdown(files, findings, score, labels, ai)
    if len(report.encode()) <= _COMMENT_BYTES:
        return report
    header = (
        f"{_summary(files, score)}\n\n> Report truncated for GitHub. See the full JSON report "
        f"for all {len(findings)} findings and AI review status.\n\n"
    )
    remaining = _COMMENT_BYTES - len(header.encode())
    lines = [header]
    for finding in sorted(findings, key=lambda f: SEVERITIES.index(f.severity), reverse=True):
        row = _finding_row(finding) + "\n"
        length = len(row.encode())
        if length > remaining:
            break
        lines.append(row)
        remaining -= length
    return "".join(lines)


def render_markdown(
    files: list[FileDiff],
    findings: list[Finding],
    score: RiskScore,
    labels: list[str],
    ai: AIReview,
) -> str:
    """Render a complete, human-readable review in Markdown."""
    lines = [_summary(files, score)]
    if labels:
        lines.append("**Suggested labels:** " + ", ".join(map(_code, labels)))
    lines.append("")

    if findings:
        lines.extend(["### Findings", ""])
        lines.extend(map(_finding_row, findings))
    else:
        lines.append("No heuristic findings. 🎉")
    lines.append("")

    if score.per_file:
        lines.extend(["### Riskiest files", ""])
        for fs in score.per_file[:5]:
            lines.append(f"- {_code(fs.path)} — {fs.level} ({fs.points} points)")
        lines.append("")

    lines.extend(["### AI review", ""])
    if ai.text:
        # Keep provider output literal, including links, mentions and code fences.
        lines.extend("    " + _visible(line) for line in ai.text.splitlines())
        lines.append("")
    lines.extend([f"_{ai.note}_", "", "---"])
    lines.append(
        "<sub>Generated by ReviewHawk. Heuristic findings are "
        "advisory; a human maintainer makes the final call.</sub>"
    )
    return "\n".join(lines) + "\n"
