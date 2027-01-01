"""Label suggestions based on PR shape and findings."""

from __future__ import annotations

from .checks import Finding
from .config import Config
from .diff import FileDiff

_DOC_SUFFIXES = (".md", ".rst", ".txt", ".adoc")
_DEPENDENCY_FILES = {
    "requirements.txt",
    "requirements-dev.txt",
    "uv.lock",
    "poetry.lock",
    "Pipfile",
    "Pipfile.lock",
    "pyproject.toml",
    "setup.py",
    "package.json",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lock",
    "Cargo.toml",
    "Cargo.lock",
    "go.mod",
    "go.sum",
    "Gemfile",
    "Gemfile.lock",
    "composer.json",
}


def suggest_labels(files: list[FileDiff], findings: list[Finding], config: Config) -> list[str]:
    """Return suggested labels (deduplicated, stable order)."""
    labels: list[str] = []
    total = sum(f.changes for f in files)
    if total < 50:
        labels.append(config.labels["size_s"])
    elif total < 200:
        labels.append(config.labels["size_m"])
    elif total < 500:
        labels.append(config.labels["size_l"])
    else:
        labels.append(config.labels["size_xl"])

    check_ids = {f.check_id for f in findings}
    if "missing-tests" in check_ids or "deleted-tests" in check_ids:
        labels.append(config.labels["needs_tests"])
    if "possible-secret" in check_ids:
        labels.append(config.labels["security_review"])

    paths = [f.path for f in files]
    dependencies = any(p.rsplit("/", 1)[-1] in _DEPENDENCY_FILES for p in paths)
    if (
        paths
        and not dependencies
        and all(p.lower().endswith(_DOC_SUFFIXES) or p.startswith("docs/") for p in paths)
    ):
        labels.append(config.labels["documentation"])
    if dependencies:
        labels.append(config.labels["dependencies"])
    if any(p.startswith(".github/workflows/") for p in paths):
        labels.append(config.labels["ci"])
    return list(dict.fromkeys(labels))
