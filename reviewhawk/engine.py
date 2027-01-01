"""A single analysis shared by the CLI and the composite Action."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .ai import AIReview, ai_review
from .checks import Finding, run_checks
from .config import ConfigError, load_config
from .diff import DiffError, FileDiff, parse_unified_diff
from .labels import suggest_labels
from .report import render_comment, render_json, render_markdown
from .sarif import render_sarif
from .scoring import RiskScore, score_pr

_RISK_ORDER = {"low": 0, "medium": 1, "high": 2}


class ReviewError(Exception):
    """A user-facing error that is safe to print."""


@dataclass
class Review:
    """All output formats and the risk gate share these analysis results."""

    files: list[FileDiff]
    findings: list[Finding]
    score: RiskScore
    labels: list[str]
    ai: AIReview

    def render(self, output_format: str) -> str:
        """Render Markdown, bounded comment Markdown, JSON or SARIF without reanalysis."""
        if output_format == "sarif":
            return render_sarif(self.findings, self.score)
        if output_format == "json":
            return render_json(self.files, self.findings, self.score, self.labels, self.ai)
        renderer = render_comment if output_format == "comment" else render_markdown
        return renderer(self.files, self.findings, self.score, self.labels, self.ai)

    def exit_code(self, fail_on: str) -> int:
        """Return 1 at or above the requested risk threshold, otherwise 0."""
        if fail_on == "never":
            return 0
        return int(_RISK_ORDER[self.score.level] >= _RISK_ORDER[fail_on])


def analyze(diff_text: str, config_path: str | Path | None = None, no_ai: bool = False) -> Review:
    """Analyze a patch once, keeping optional external input out of the score."""
    try:
        if config_path and not Path(config_path).is_file():
            raise ConfigError("the specified file does not exist or is not a regular file")
        config = load_config(config_path)
    except ConfigError as exc:
        raise ReviewError(f"cannot read config: {exc}") from exc
    except (OSError, ValueError, RecursionError) as exc:
        # An invalid TOML value may include private data. Keep it out of job logs.
        raise ReviewError(f"cannot read config ({type(exc).__name__})") from exc

    try:
        files = parse_unified_diff(diff_text)
    except DiffError as exc:
        raise ReviewError(str(exc)) from exc
    if not files and diff_text.strip():
        raise ReviewError("no unified diff found, check the input or run git diff --no-color")
    findings = run_checks(files, config)
    score = score_pr(files, findings)
    labels = suggest_labels(files, findings, config)
    if no_ai:
        ai = AIReview(None, "AI review skipped: --no-ai given.")
    elif config.ignore_paths and any(
        config.is_ignored(path) for f in files for path in (f.old_path, f.new_path) if path
    ):
        ai = AIReview(None, "AI review skipped: the diff includes an ignored path.")
    else:
        ai = ai_review(diff_text)
    return Review(files, findings, score, labels, ai)
