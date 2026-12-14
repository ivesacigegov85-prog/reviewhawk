"""Command-line interface.

Exit codes:
    0  success (and risk below any --fail-on threshold)
    1  risk level met the --fail-on threshold
    2  usage or I/O error (bad arguments, unreadable diff/config)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .ai import ai_review
from .checks import run_checks
from .config import load_config
from .diff import parse_unified_diff
from .labels import suggest_labels
from .report import render_json, render_markdown
from .scoring import score_pr
from .triage import classify_issue

_RISK_ORDER = {"low": 0, "medium": 1, "high": 2}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reviewhawk",
        description="PR review automation for open-source maintainers.")
    parser.add_argument("--version", action="version",
                        version=f"reviewhawk {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    review = sub.add_parser("review", help="Review a unified diff.")
    review.add_argument("--diff", required=True,
                        help="Path to a .patch/.diff file, or - for stdin.")
    review.add_argument("--format", choices=("markdown", "json"),
                        default="markdown")
    review.add_argument("--output", help="Write report to this path "
                                         "instead of stdout.")
    review.add_argument("--config", help="Path to reviewhawk.toml.")
    review.add_argument("--no-ai", action="store_true",
                        help="Skip AI review even if OPENAI_API_KEY is set.")
    review.add_argument("--fail-on", choices=("never", "medium", "high"),
                        default="never",
                        help="Exit 1 when risk reaches this level.")

    triage = sub.add_parser("triage", help="Classify an issue by keywords.")
    triage.add_argument("--title", required=True)
    triage.add_argument("--body", default="")
    triage.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def _cmd_review(args: argparse.Namespace) -> int:
    try:
        if args.diff == "-":
            diff_text = sys.stdin.read()
        else:
            diff_text = Path(args.diff).read_text(encoding="utf-8",
                                                   errors="replace")
    except OSError as exc:
        print(f"error: cannot read diff: {exc}", file=sys.stderr)
        return 2

    config = load_config(args.config)
    files = parse_unified_diff(diff_text)
    findings = run_checks(files, config)
    score = score_pr(files, findings)
    labels = suggest_labels(files, findings, config)
    if args.no_ai:
        from .ai import AIReview
        ai = AIReview(None, "AI review skipped: --no-ai given.")
    else:
        ai = ai_review(diff_text)

    if args.format == "json":
        output = render_json(files, findings, score, labels, ai)
    else:
        output = render_markdown(files, findings, score, labels, ai)

    if args.output:
        try:
            Path(args.output).write_text(output, encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write output: {exc}", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(output)
        if not output.endswith("\n"):
            sys.stdout.write("\n")

    if (args.fail_on != "never"
            and _RISK_ORDER[score.level] >= _RISK_ORDER[args.fail_on]):
        return 1
    return 0


def _cmd_triage(args: argparse.Namespace) -> int:
    result = classify_issue(args.title, args.body)
    if args.format == "json":
        print(json.dumps({"label": result.label,
                          "confidence": result.confidence,
                          "scores": result.scores}, indent=2))
    else:
        print(f"label: {result.label}")
        print(f"confidence: {result.confidence:.3f}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "review":
        return _cmd_review(args)
    if args.command == "triage":
        return _cmd_triage(args)
    return 2  # pragma: no cover - argparse enforces subcommands
