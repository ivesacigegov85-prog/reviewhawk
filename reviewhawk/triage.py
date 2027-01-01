"""Keyword-based issue triage classification."""

from __future__ import annotations

import re
from dataclasses import dataclass

# ASCII word boundaries keep "debug" out of "bug" while matching "出现Error".
# Rule order also defines the tie-break, independent of input language.
_RULES: dict[str, list[tuple[str, int]]] = {
    "security": [
        (r"\b(?:security|vulnerabilit(?:y|ies)|cve|xss|exploits?)\b|漏洞|越权|泄露|泄漏密钥", 3),
        (r"\b(?:injections?|leaks?|credentials?)\b|注入|安全风险", 2),
    ],
    "bug": [
        (
            r"\b(?:bugs?|crash(?:es|ed|ing)?|tracebacks?|regressions?|not working)\b"
            r"|崩溃|闪退|报错|故障|无法使用",
            3,
        ),
        (r"\b(?:errors?|exceptions?|fail(?:s|ed|ing|ure)?|broken)\b|异常|失败|错误|卡死", 2),
        (r"\bunexpected\b", 1),
    ],
    "documentation": [
        (r"\bdocumentation\b|文档|错别字", 3),
        (r"\b(?:docs?|readme|typos?|tutorials?)\b|教程|示例|说明书", 2),
        (r"\bexamples?\b", 1),
    ],
    "enhancement": [
        (r"\b(?:feature requests?|enhancements?)\b|功能请求|新功能|希望支持", 3),
        (r"\b(?:add support|would be nice|proposals?|suggestions?)\b|建议|增加|新增|优化", 2),
        (r"\bimprove(?:s|d|ments?)?\b|改进", 1),
    ],
    "question": [
        (r"\bhow do i\b|如何|怎么|请问", 3),
        (r"\b(?:how to|questions?|why does)\b|为什么|求助", 2),
        (r"\bhelp\b|[?？]", 1),
    ],
}


@dataclass
class TriageResult:
    """Winning label, share of total weight and nonzero scores by label."""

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
        for pattern, weight in rules:
            score += weight * 2 * len(re.findall(pattern, title_l, flags=re.ASCII))
            score += weight * len(re.findall(pattern, body_l, flags=re.ASCII))
        if score:
            scores[label] = score
    if not scores:
        return TriageResult("question", 0.0, {})
    # Deterministic tie-break: highest score, then rule order above.
    best = max(_RULES, key=lambda label: scores.get(label, 0))
    confidence = round(scores[best] / sum(scores.values()), 3)
    return TriageResult(best, confidence, scores)
