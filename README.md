# ReviewHawk 🦅

![CI](https://github.com/ivesacigegov85-prog/reviewhawk/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**PR review automation for open-source maintainers.** ReviewHawk reads a
pull request diff and produces a structured first-pass review: heuristic
checks, a risk score with reasons, suggested labels, and — optionally —
an AI review. It is designed to save maintainers triage time, not to
replace human judgment.

The core is **Python 3.10+ standard library only**: no pip installs are
needed to run the CLI or the test suite.

> Status: early release (0.1.0). The heuristic engine, CLI, and GitHub
> Action work today; expect rough edges and please file issues.

## Features

- **Unified diff parser** — files, hunks, added/removed lines with line
  numbers, binary-file and rename detection.
- **Heuristic checks** on added lines:
  - TODO/FIXME/HACK markers
  - leftover debug output (`print`, `console.log`, `debugger`, `pdb`)
  - possible hardcoded secrets (location only — values are never echoed)
  - very long lines, oversized PRs
  - source changes without test changes, deleted test files
- **Risk scoring** per file and overall (low/medium/high), every point
  explained.
- **Label suggestions** — `size/S|M|L|XL`, `needs-tests`,
  `security-review`, `documentation`, `dependencies`, `ci`.
- **Optional AI review** via any OpenAI-compatible chat completions
  endpoint. Without a key, everything runs fully offline; API failures
  fall back to heuristics with a note in the report.
- **Issue triage** — keyword classification into `bug`, `enhancement`,
  `documentation`, `question`, or `security`, with a confidence score.
- **GitHub Action** — posts/updates one PR comment and applies the
  suggested labels.

## Quick start

```bash
git clone https://github.com/ivesacigegov85-prog/reviewhawk.git
cd reviewhawk

# Review a patch file (Markdown report to stdout)
python -m reviewhawk review --diff examples/sample.patch

# Or pipe a diff from git
git diff main...HEAD | python -m reviewhawk review --diff -

# JSON output for tooling
python -m reviewhawk review --diff change.patch --format json

# Classify an issue
python -m reviewhawk triage --title "Crash on save" --body "Traceback attached"
```

See [`examples/sample-report.md`](examples/sample-report.md) for the
report generated from [`examples/sample.patch`](examples/sample.patch).

## GitHub Action

Copy [`examples/reviewhawk.yml`](examples/reviewhawk.yml) to
`.github/workflows/reviewhawk.yml` in your repository. It runs on every
pull request, posts (or updates) a single ReviewHawk comment, and
applies the suggested labels.

Required permissions: `contents: read`, `pull-requests: write`.

To enable the AI review, add an `OPENAI_API_KEY` repository secret; the
workflow passes it through. Without the secret, the action runs in
heuristics-only mode.

## CLI reference

```
python -m reviewhawk review --diff <path|-> [--format markdown|json]
                            [--output <path>] [--config <path>]
                            [--no-ai] [--fail-on never|medium|high]
python -m reviewhawk triage --title <text> [--body <text>]
                            [--format text|json]
```

Exit codes: `0` success, `1` risk met the `--fail-on` threshold,
`2` usage or I/O error.

## Configuration

Optional `reviewhawk.toml` in the repository root:

```toml
[reviewhawk]
max_line_length = 120
large_pr_lines = 500
ignore_paths = ["vendor/*", "*.min.js"]
disabled_checks = ["long-line"]

[reviewhawk.labels]
needs_tests = "tests-needed"
security_review = "security-review"
```

Check IDs: `todo-marker`, `debug-print`, `possible-secret`,
`long-line`, `large-pr`, `missing-tests`, `deleted-tests`,
`binary-file`.

## AI review mode

Set environment variables (never commit keys):

| Variable | Purpose | Default |
| --- | --- | --- |
| `OPENAI_API_KEY` | Enables AI review | unset (offline mode) |
| `REVIEWHAWK_MODEL` | Model name | `gpt-4o-mini` |
| `OPENAI_BASE_URL` | OpenAI-compatible base URL | `https://api.openai.com/v1` |

The diff (truncated at 60k characters) is sent to the endpoint you
configure. If the call fails for any reason, the report notes it and
falls back to heuristics only.

## Development

```bash
python -m unittest discover -s tests -v
```

## Roadmap

- [ ] Inline review comments on specific lines (GitHub reviews API)
- [ ] Per-language check packs (Go, Rust, TypeScript)
- [ ] Configurable risk weights
- [ ] Issue triage as a GitHub Action mode
- [ ] SARIF output for code-scanning dashboards

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports, check ideas, and
false-positive examples are especially welcome.

## License

[MIT](LICENSE)
