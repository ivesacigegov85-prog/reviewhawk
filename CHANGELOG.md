# Changelog

All notable changes to ReviewHawk are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/);
versioning follows [Semantic Versioning](https://semver.org/).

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
