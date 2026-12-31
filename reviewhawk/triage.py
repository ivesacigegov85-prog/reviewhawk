"""Keyword-based issue triage classification."""

from __future__ import annotations

import re
from dataclasses import dataclass

_RULES: dict[str, list[tuple[str, int]]] = {
    "security": [
        ("security", 3),
        ("vulnerability", 3),
        ("cve", 3),
        ("xss", 3),
        ("injection", 2),
        ("leak", 2),
        ("credential", 2),
        ("exploit", 3),
    ],
    "bug": [
        ("bug", 3),
        ("crash", 3),
        ("error", 2),
        ("exception", 2),
        ("traceback", 3),
        ("fails", 2),
        ("broken", 2),
        ("regression", 3),
        ("not working", 3),
        ("unexpected", 1),
    ],
    "documentation": [
        ("documentation", 3),
        ("docs", 2),
        ("readme", 2),
        ("typo", 2),
        ("example", 1),
        ("tutorial", 2),
    ],
    "enhancement": [
        ("feature request", 3),
        ("enhancement", 3),
        ("add support", 2),
        ("would be nice", 2),
        ("proposal", 2),
        ("improve", 1),
        ("suggestion", 2),
    ],
    "question": [
        ("how do i", 3),
        ("how to", 2),
        ("question", 2),
        ("why does", 2),
        ("help", 1),
        ("?", 1),
    ],
}


@dataclass
class TriageResult:
    label: str
    confidence: float  # 0.0 - 1.0
    scores: dict[str, int]


def classify_issue(title: str, body: str = "") -> TriageResult:
    """Classify an issue into one label with a confidence estimate.

    Title matches count double. Confidence is the winning label's share
    of the total matched weight; no matches yields ``question`` at 0.0.
    """
    title_l = title.lower()
    body_l = body.lower()
    scores: dict[str, int] = {}
    for label, rules in _RULES.items():
        score = 0
        for keyword, weight in rules:
            pattern = re.escape(keyword)
            score += weight * 2 * len(re.findall(pattern, title_l))
            score += weight * len(re.findall(pattern, body_l))
        if score:
            scores[label] = score
    if not scores:
        return TriageResult("question", 0.0, {})
    # Deterministic tie-break: highest score, then rule order above.
    best = max(_RULES, key=lambda label: scores.get(label, 0))
    confidence = round(scores[best] / sum(scores.values()), 3)
    return TriageResult(best, confidence, scores)
