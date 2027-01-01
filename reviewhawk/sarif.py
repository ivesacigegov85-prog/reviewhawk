"""Export line-level findings as SARIF 2.1.0 without source snippets."""

from __future__ import annotations

import json
from pathlib import PureWindowsPath
from urllib.parse import quote

from . import __version__
from .checks import Finding
from .scoring import RiskScore

_PROJECT = "https://github.com/ivesacigegov85-prog/reviewhawk"
_LEVELS = {"info": "note", "warning": "warning", "error": "error"}
_DESCRIPTIONS = {
    "todo-marker": "Unresolved marker in an added line",
    "debug-print": "Possible diagnostic output or breakpoint",
    "possible-secret": "Possible hardcoded credential",
    "long-line": "Line exceeds the configured length limit",
}


def render_sarif(findings: list[Finding], score: RiskScore) -> str:
    """Keep PR-wide findings in the risk total without inventing locations."""
    rules: list[dict[str, object]] = []
    indexes: dict[str, int] = {}
    results = []
    for finding in findings:
        if not finding.line or finding.line < 1:
            continue
        path = PureWindowsPath(finding.path)
        if path.anchor or ".." in path.parts:
            continue
        rule_id = finding.check_id
        level = _LEVELS[finding.severity]
        if rule_id not in indexes:
            indexes[rule_id] = len(rules)
            rules.append(
                {
                    "id": rule_id,
                    "shortDescription": {"text": _DESCRIPTIONS[rule_id]},
                    "defaultConfiguration": {"level": level},
                    "helpUri": f"{_PROJECT}/blob/main/docs/configuration.md#checks-and-scoring",
                }
            )
        results.append(
            {
                "ruleId": rule_id,
                "ruleIndex": indexes[rule_id],
                "level": level,
                "message": {"text": finding.message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": quote(finding.path)},
                            "region": {"startLine": finding.line},
                        }
                    }
                ],
            }
        )

    driver = {
        "name": "ReviewHawk",
        "version": __version__,
        "informationUri": _PROJECT,
        "rules": rules,
    }
    run = {
        "tool": {"driver": driver},
        "results": results,
        "properties": {
            "riskPoints": score.points,
            "riskLevel": score.level,
            "unlocatedFindings": len(findings) - len(results),
        },
    }
    return json.dumps(
        {
            "$schema": (
                "https://docs.oasis-open.org/sarif/sarif/v2.1.0/os/schemas/sarif-schema-2.1.0.json"
            ),
            "version": "2.1.0",
            "runs": [run],
        },
        ensure_ascii=False,
    )
