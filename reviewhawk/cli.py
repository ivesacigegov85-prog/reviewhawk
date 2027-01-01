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
from .engine import ReviewError, analyze
from .triage import classify_issue


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reviewhawk", description="PR review automation for open-source maintainers."
    )
    parser.add_argument("--version", action="version", version=f"reviewhawk {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    review = sub.add_parser("review", help="Review a unified diff.")
    review.add_argument(
        "--diff", required=True, help="Path to a .patch/.diff file, or - for stdin."
    )
    review.add_argument("--format", choices=("markdown", "json", "sarif"), default="markdown")
    review.add_argument("--output", help="Write report to this path instead of stdout.")
    review.add_argument("--config", help="Path to reviewhawk.toml.")
    review.add_argument(
        "--no-ai", action="store_true", help="Skip AI review even if OPENAI_API_KEY is set."
    )
    review.add_argument(
        "--fail-on",
        choices=("never", "medium", "high"),
        default="never",
        help="Exit 1 when risk reaches this level.",
    )

    triage = sub.add_parser("triage", help="Classify an issue by keywords.")
    triage.add_argument("--title", required=True)
    triage.add_argument("--body", default="")
    triage.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def _cmd_review(args: argparse.Namespace) -> int:
    try:
        if args.diff == "-":
            # Pipes carry Git's UTF-8 bytes regardless of the console code page.
            if hasattr(sys.stdin, "buffer"):
                diff_text = sys.stdin.buffer.read().decode("utf-8", errors="replace")
            else:
                diff_text = sys.stdin.read()
        else:
            diff_text = Path(args.diff).read_text(encoding="utf-8", errors="replace")
    except (OSError, UnicodeError) as exc:
        print(f"error: cannot read diff: {exc}", file=sys.stderr)
        return 2

    try:
        result = analyze(diff_text, args.config, args.no_ai or args.format == "sarif")
    except ReviewError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    output = result.render(args.format)
    try:
        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            text = output if output.endswith("\n") else output + "\n"
            if hasattr(sys.stdout, "buffer"):
                sys.stdout.buffer.write(text.encode("utf-8"))
            else:
                sys.stdout.write(text)
    except (OSError, UnicodeError) as exc:
        print(f"error: cannot write output: {exc}", file=sys.stderr)
        return 2
    return result.exit_code(args.fail_on)


def _cmd_triage(args: argparse.Namespace) -> int:
    result = classify_issue(args.title, args.body)
    if args.format == "json":
        print(
            json.dumps(
                {"label": result.label, "confidence": result.confidence, "scores": result.scores},
                indent=2,
            )
        )
    else:
        print(f"label: {result.label}")
        print(f"confidence: {result.confidence:.3f}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Dispatch a CLI command and return its process exit code."""
    args = _build_parser().parse_args(argv)
    if args.command == "review":
        return _cmd_review(args)
    return _cmd_triage(args)
