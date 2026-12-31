"""Internal adapter for action.yml. Only write single-line step outputs."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from .engine import ReviewError, analyze


def run(directory: Path, workspace: Path, config: str, fail_on: str, output: Path) -> int:
    if fail_on not in {"never", "medium", "high"}:
        raise ReviewError("fail-on must be never, medium or high")
    patch = (directory / "reviewhawk.patch").read_text(encoding="utf-8", errors="replace")
    config_path = (workspace / config).resolve() if config else None
    if config_path and not config_path.is_relative_to(workspace.resolve()):
        raise ReviewError("config must be inside the workspace")
    result = analyze(patch, config_path)
    report_path = directory / "reviewhawk-report.md"
    outputs = {
        "report-path": str(report_path),
        "labels": ",".join(result.labels),
        "risk": result.score.level,
    }
    if any("\n" in value or "\r" in value for value in outputs.values()):
        raise ReviewError("Action outputs must be single-line values")
    report_path.write_text(result.render("markdown"), encoding="utf-8")
    (directory / "reviewhawk-report.json").write_text(result.render("json"), encoding="utf-8")
    with output.open("a", encoding="utf-8") as stream:
        for key, value in outputs.items():
            stream.write(f"{key}={value}\n")
    return result.exit_code(fail_on)


def main() -> int:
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
