"""Configuration loading from ``reviewhawk.toml`` (standard library only)."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, field
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # Python 3.10 fallback: config file optional
    tomllib = None  # type: ignore[assignment]

DEFAULT_LABELS = {
    "size_s": "size/S",
    "size_m": "size/M",
    "size_l": "size/L",
    "size_xl": "size/XL",
    "needs_tests": "needs-tests",
    "security_review": "security-review",
    "documentation": "documentation",
    "dependencies": "dependencies",
    "ci": "ci",
}


@dataclass
class Config:
    """ReviewHawk settings with sensible defaults."""

    max_line_length: int = 120
    large_pr_lines: int = 500
    ignore_paths: list[str] = field(default_factory=list)
    disabled_checks: set[str] = field(default_factory=set)
    labels: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_LABELS))

    def is_ignored(self, path: str) -> bool:
        return any(fnmatch.fnmatch(path, pat) for pat in self.ignore_paths)

    def check_enabled(self, check_id: str) -> bool:
        return check_id not in self.disabled_checks


def load_config(path: str | Path | None = None) -> Config:
    """Load config from *path*, or ``./reviewhawk.toml`` if it exists.

    Missing file or missing tomllib (Python 3.10) yields defaults.
    """
    cfg = Config()
    candidate = Path(path) if path else Path("reviewhawk.toml")
    if tomllib is None or not candidate.is_file():
        return cfg
    with candidate.open("rb") as fh:
        data = tomllib.load(fh)
    section = data.get("reviewhawk", data)
    if not isinstance(section, dict):
        raise ValueError("reviewhawk must be a TOML table")
    for name in ("ignore_paths", "disabled_checks"):
        if name in section and not isinstance(section[name], list):
            raise ValueError(f"{name} must be a TOML array")
    if "max_line_length" in section:
        cfg.max_line_length = int(section["max_line_length"])
    if "large_pr_lines" in section:
        cfg.large_pr_lines = int(section["large_pr_lines"])
    if "ignore_paths" in section:
        cfg.ignore_paths = [str(p) for p in section["ignore_paths"]]
    if "disabled_checks" in section:
        cfg.disabled_checks = {str(c) for c in section["disabled_checks"]}
    labels = section.get("labels", {})
    if not isinstance(labels, dict):
        raise ValueError("labels must be a TOML table")
    for key, value in labels.items():
        if key in cfg.labels:
            cfg.labels[key] = str(value)
    return cfg
