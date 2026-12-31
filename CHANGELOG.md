# Changelog

All notable changes to ReviewHawk are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/);
versioning follows [Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- Guides for setup, scoring, configuration, development and releases.
- Issue forms, pull request and release templates, and conduct and security policies.
- Offline regression tests, a six-version CI matrix, a wheel installation check,
  and an 80% minimum for combined line and branch coverage.

### Changed

- Share one analysis between the Markdown and JSON outputs of the Action.
- Read the package version from one source, aligned with the latest Marketplace tag.
- Update the example workflow to v0.1.1. Make remote review opt-in in the example
  and skip publication on read-only fork and Dependabot events.

### Fixed

- Report malformed configuration as a CLI error and handle non-text provider responses.
- Use job-specific report files and validate single-line Action outputs.

## [0.1.1](https://github.com/ivesacigegov85-prog/reviewhawk/releases/tag/v0.1.1) - 2026-12-14

### Changed

- Renamed the Action to **ReviewHawk PR Review** and added the repository review workflow.

## [0.1.0] - 2026-12-14

### Added

- Unified diff parser (files, hunks, line numbers, binary/rename detection).
- Heuristic checks: TODO/FIXME/HACK markers, debug output, possible
  hardcoded secrets (redacted), long lines, large PRs, missing tests,
  deleted test files, binary files.
- Per-file and overall risk scoring (low/medium/high) with reasons.
- Label suggestions: size, needs-tests, security-review, documentation,
  dependencies, ci.
- Optional AI review via OpenAI-compatible endpoints
  (`OPENAI_API_KEY`, `REVIEWHAWK_MODEL`, `OPENAI_BASE_URL`) with graceful
  fallback to heuristics-only mode.
- Issue triage classification with confidence scores.
- CLI: `review` and `triage` subcommands, Markdown/JSON output,
  `--fail-on` exit-code gating.
- `reviewhawk.toml` configuration (thresholds, ignore paths, disabled
  checks, label names).
- GitHub Action (`action.yml`) plus example workflow that posts/updates
  a PR comment and applies suggested labels.
- English and Chinese READMEs, example patch and generated report.
