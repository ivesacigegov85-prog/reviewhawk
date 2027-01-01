"""A single analysis shared by the CLI and the composite Action."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .ai import AIReview, ai_review
from .checks import Finding, run_checks
from .config import ConfigError, load_config
from .diff import FileDiff, parse_unified_diff
from .labels import suggest_labels
from .report import render_json, render_markdown
from .scoring import RiskScore, score_pr

_RISK_ORDER = {"low": 0, "medium": 1, "high": 2}


class ReviewError(Exception):
    """A user-facing error that is safe to print."""


@dataclass
class Review:
    files: list[FileDiff]
    findings: list[Finding]
    score: RiskScore
    labels: list[str]
    ai: AIReview

    def render(self, output_format: str) -> str:
        renderer = render_json if output_format == "json" else render_markdown
        return renderer(self.files, self.findings, self.score, self.labels, self.ai)

    def exit_code(self, fail_on: str) -> int:
        if fail_on == "never":
            return 0
        return int(_RISK_ORDER[self.score.level] >= _RISK_ORDER[fail_on])


def analyze(diff_text: str, config_path: str | Path | None = None, no_ai: bool = False) -> Review:
    try:
        config = load_config(config_path)
    except ConfigError as exc:
        raise ReviewError(f"cannot read config: {exc}") from exc
    except (OSError, ValueError, RecursionError) as exc:
        # An invalid TOML value may include private data. Keep it out of job logs.
        raise ReviewError(f"cannot read config ({type(exc).__name__})") from exc

    files = parse_unified_diff(diff_text)
    findings = run_checks(files, config)
    score = score_pr(files, findings)
    labels = suggest_labels(files, findings, config)
    ai = AIReview(None, "AI review skipped: --no-ai given.") if no_ai else ai_review(diff_text)
    return Review(files, findings, score, labels, ai)
