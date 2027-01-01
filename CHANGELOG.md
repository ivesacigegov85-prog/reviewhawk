# Changelog

All notable changes to ReviewHawk are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/);
versioning follows [Semantic Versioning](https://semver.org/).

## Unreleased

## [0.2.0](https://github.com/ivesacigegov85-prog/reviewhawk/releases/tag/v0.2.0) - 2027-01-01

### Added

- SARIF 2.1.0 for line findings, JSON file scores and three new Action outputs
  (`json-path`, `sarif-path` and `risk-points`). CLI SARIF export always stays local.
- English and Simplified Chinese issue classification with word boundaries for English keywords.
- [Release measurements](docs/quality.md), reproducible performance comparisons and a Windows CI job.
- Guides for setup, scoring, configuration, development and releases.
- Issue forms, pull request and release templates, and conduct and security policies.
- Offline tests for Python 3.10–3.15, default Pylint checks, full statement and branch coverage,
  and tests of the packaged source and wheel.

### Changed

- The Action analyzes the patch once. Oversized comments prioritize severe findings,
  while JSON keeps the full review. Risk weights, caps and gate thresholds remain unchanged.
- Optional AI requests skip ignored paths and suspected credentials. Non-local endpoints
  require HTTPS. Provider replies are limited to 1 MiB and rendered as literal text.
- Explicit config paths must exist. Validation rejects malformed thresholds, arrays and labels.
  Non-patch text and unsupported combined diffs return exit code 2.
- Read the package version from a single source. Skip publishing on fork and Dependabot events.

### Fixed

- Parse multiple plain diffs, quoted and Unicode paths, timestamped headers, copies and
  header-like edits in hunks. Preserve UTF-8 on Windows pipes.
- Do not count test deletion alone as test coverage. Match credential placeholders by
  value and handle exact quoted configuration keys.
- Recognize common dependency lockfiles and keep dependency manifests out of docs-only labels.
- Handle malformed provider responses without disrupting local results.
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
