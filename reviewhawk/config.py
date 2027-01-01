"""Configuration loading from ``reviewhawk.toml`` (standard library only)."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, field
from pathlib import Path

try:  # Python 3.11+
    import tomllib as TOML
except ModuleNotFoundError:  # Python 3.10 fallback: config file optional
    TOML = None  # type: ignore[assignment]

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


class ConfigError(ValueError):
    """A validation error that names the field without revealing its value."""


@dataclass
class Config:
    """ReviewHawk settings with sensible defaults."""

    max_line_length: int = 120
    large_pr_lines: int = 500
    ignore_paths: list[str] = field(default_factory=list)
    disabled_checks: set[str] = field(default_factory=set)
    labels: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_LABELS))

    def is_ignored(self, path: str) -> bool:
        """Match Git paths case-sensitively on every operating system."""
        return any(fnmatch.fnmatchcase(path, pat) for pat in self.ignore_paths)

    def check_enabled(self, check_id: str) -> bool:
        """Enable checks unless their exact ID is listed in the configuration."""
        return check_id not in self.disabled_checks


def load_config(path: str | Path | None = None) -> Config:
    """Load config from *path*, or ``./reviewhawk.toml`` if it exists.

    Missing file or missing tomllib (Python 3.10) yields defaults.
    """
    cfg = Config()
    candidate = Path(path) if path else Path("reviewhawk.toml")
    if TOML is None or not candidate.is_file():
        return cfg
    with candidate.open("rb") as fh:
        data = TOML.load(fh)
    section = data.get("reviewhawk", data)
    if not isinstance(section, dict):
        raise ConfigError("reviewhawk must be a TOML table")
    for name in ("max_line_length", "large_pr_lines"):
        if name in section:
            value = section[name]
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ConfigError(f"{name} must be a non-negative integer")
            setattr(cfg, name, value)
    for name in ("ignore_paths", "disabled_checks"):
        items = section.get(name, [])
        if not isinstance(items, list) or not all(isinstance(i, str) and i.strip() for i in items):
            raise ConfigError(f"{name} must be an array of non-empty strings")
    cfg.ignore_paths = section.get("ignore_paths", [])
    cfg.disabled_checks = set(section.get("disabled_checks", []))
    labels = section.get("labels", {})
    if not isinstance(labels, dict):
        raise ConfigError("labels must be a TOML table")
    for key, value in labels.items():
        if key in cfg.labels:
            if (
                not isinstance(value, str)
                or not value.strip()
                or not value.isprintable()
                or "," in value
            ):
                raise ConfigError(
                    f"labels.{key} must be a non-empty printable string without commas"
                )
            cfg.labels[key] = value
    return cfg
