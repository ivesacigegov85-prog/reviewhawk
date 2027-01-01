"""Risk scoring per file and for the whole PR."""

from __future__ import annotations

from dataclasses import dataclass, field

from .checks import Finding
from .diff import FileDiff

_POINTS = {
    "possible-secret": 40,
    "deleted-tests": 25,
    "missing-tests": 15,
    "large-pr": 15,
    "debug-print": 10,
    "binary-file": 5,
    "todo-marker": 3,
    "long-line": 1,
}
# Cap repeated low-severity findings so one noisy file cannot dominate.
_CAPS = {"todo-marker": 9, "long-line": 10, "debug-print": 30}


@dataclass
class FileScore:
    """Points attributed to a specific path after applying PR-wide caps."""

    path: str
    points: int
    level: str
    reasons: list[str] = field(default_factory=list)


@dataclass
class RiskScore:
    """Overall risk including PR-wide findings, with files sorted by decreasing risk."""

    points: int
    level: str  # "low" | "medium" | "high"
    reasons: list[str] = field(default_factory=list)
    per_file: list[FileScore] = field(default_factory=list)


def _level(points: int) -> str:
    if points >= 50:
        return "high"
    if points >= 20:
        return "medium"
    return "low"


def score_pr(files: list[FileDiff], findings: list[Finding]) -> RiskScore:
    """Score a PR from its findings; every point carries a reason."""
    per_file_points: dict[str, int] = {f.path: 0 for f in files}
    per_file_reasons: dict[str, list[str]] = {f.path: [] for f in files}
    check_totals: dict[str, int] = {}
    reasons: list[str] = []
    total = 0

    for finding in findings:
        base = _POINTS.get(finding.check_id, 5)
        cap = _CAPS.get(finding.check_id)
        already = check_totals.get(finding.check_id, 0)
        points = base if cap is None else max(0, min(base, cap - already))
        check_totals[finding.check_id] = already + points
        if points == 0:
            continue
        total += points
        where = finding.path
        if finding.line is not None:
            where = f"{finding.path}:{finding.line}"
        reason = f"+{points} {finding.check_id} at {where}"
        reasons.append(reason)
        if finding.path in per_file_points:
            per_file_points[finding.path] += points
            per_file_reasons[finding.path].append(reason)

    per_file = [
        FileScore(path, pts, _level(pts), per_file_reasons[path])
        for path, pts in sorted(per_file_points.items(), key=lambda kv: -kv[1])
        if pts > 0
    ]
    return RiskScore(total, _level(total), reasons, per_file)
