"""Internal adapter for action.yml. Only write single-line step outputs."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from .engine import ReviewError, analyze


def run(directory: Path, workspace: Path, config: str, fail_on: str, output: Path) -> int:
    """Write all three reports and append step outputs before applying the risk gate."""
    if fail_on not in {"never", "medium", "high"}:
        raise ReviewError("fail-on must be never, medium or high")
    patch = (directory / "reviewhawk.patch").read_text(encoding="utf-8", errors="replace")
    config_path = (workspace / config).resolve() if config else None
    if config_path and not config_path.is_relative_to(workspace.resolve()):
        raise ReviewError("config must be inside the workspace")
    result = analyze(patch, config_path)
    report_path = directory / "reviewhawk-report.md"
    json_path = directory / "reviewhawk-report.json"
    sarif_path = directory / "reviewhawk-report.sarif"
    outputs = {
        "report-path": str(report_path),
        "json-path": str(json_path),
        "sarif-path": str(sarif_path),
        "risk-points": str(result.score.points),
        "labels": ",".join(result.labels),
        "risk": result.score.level,
    }
    if any("\n" in value or "\r" in value for value in outputs.values()):
        raise ReviewError("Action outputs must be single-line values")
    report_path.write_text(result.render("comment"), encoding="utf-8", newline="\n")
    json_path.write_text(result.render("json"), encoding="utf-8")
    sarif_path.write_text(result.render("sarif"), encoding="utf-8")
    with output.open("a", encoding="utf-8") as stream:
        for key, value in outputs.items():
            stream.write(f"{key}={value}\n")
    return result.exit_code(fail_on)


def main() -> int:
    """Read the composite Action environment and translate setup errors to exit code 2."""
    try:
        return run(
            Path(os.environ["REVIEW_DIR"]),
            Path(os.environ["GITHUB_WORKSPACE"]),
            os.environ["REVIEW_CONFIG"],
            os.environ["REVIEW_FAIL_ON"],
            Path(os.environ["GITHUB_OUTPUT"]),
        )
    except (ReviewError, OSError, KeyError, UnicodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
