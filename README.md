# ReviewHawk

[![CI on main](https://github.com/ivesacigegov85-prog/reviewhawk/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ivesacigegov85-prog/reviewhawk/actions/workflows/ci.yml)
[![GitHub Marketplace](https://img.shields.io/badge/Marketplace-ReviewHawk-f97316?logo=github)](https://github.com/marketplace/actions/reviewhawk-pr-review)
[![Latest release](https://img.shields.io/github/v/release/ivesacigegov85-prog/reviewhawk)](https://github.com/ivesacigegov85-prog/reviewhawk/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-16855b)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-356fa0?logo=python&logoColor=white)](docs/usage.md)

**ReviewHawk turns a pull request diff into a short, explainable review so maintainers can decide where to look first.**

[Try it locally](#local-cli) · [GitHub Actions](#github-actions) · [Sample report](examples/sample-report.md) · [中文](README.zh-CN.md)

## What you get

- **Eight checks** for forgotten debug statements, possible credentials, test gaps, oversized changes and more.
- **Risk by file and PR** with a reason for every point and an optional CI gate.
- **Suggested labels** for change size, test needs, security review, dependencies, documentation and CI.
- **Markdown for people and JSON for tools**, generated from unified diffs.
- **Issue triage** with keyword scores and confidence, available in the CLI.
- **Optional AI review** through a compatible chat completions endpoint. The default review runs locally with the Python standard library.

## GitHub Actions

Open [ReviewHawk PR Review on Marketplace](https://github.com/marketplace/actions/reviewhawk-pr-review)
and add this file at `.github/workflows/reviewhawk.yml` in your repository. Open a pull request and read the job summary.

```yaml
name: ReviewHawk
on: pull_request

permissions:
  contents: read
  pull-requests: read

jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: ivesacigegov85-prog/reviewhawk@v0.1.1
        id: review
        with:
          fail-on: never
      - name: Show the review
        if: always() && steps.review.outputs.report-path != ''
        env:
          REPORT: ${{ steps.review.outputs.report-path }}
        run: cat "$REPORT" >> "$GITHUB_STEP_SUMMARY"
```

The Action exposes `report-path`, `risk` and `labels`. It does not post to the PR itself.
For a single updated comment and label automation, see the
[write-enabled example](examples/reviewhawk.yml). Read [the permissions guide](docs/usage.md#run-on-github)
before enabling it.

## Local CLI

```bash
git clone https://github.com/ivesacigegov85-prog/reviewhawk.git
cd reviewhawk
python -m reviewhawk review --diff examples/sample.patch --no-ai
git diff --no-color main...HEAD | python -m reviewhawk review --diff - --format json --no-ai
python -m reviewhawk triage --title "Crash when saving a draft" --format json
```

Use Python 3.10+ to run directly from source, or `python -m pip install .` to install the
`reviewhawk` command. Python 3.11+ supports TOML configuration.

## Example output

An excerpt from the [sample report](examples/sample-report.md) for [this patch](examples/sample.patch) follows.

> **Risk** 🔴 high (73 points)\
> **Files changed** 3 (+6 / -0)\
> **Suggested labels** `size/S`, `needs-tests`, `security-review`
>
> - ⚠️ **debug-print** in `src/auth.py` at line 12
> - 🚨 **possible-secret** in `src/auth.py` at line 13, value redacted
> - ⚠️ **missing-tests** for the source change

The [scoring walkthrough](docs/architecture.md#worked-example) explains where all 73 points came from.

## Configuration

Save a `reviewhawk.toml` in your working directory or pass `--config path/to/file.toml`.
In Actions, check out the file and pass its relative path through the `config` input.

```toml
[reviewhawk]
max_line_length = 100
large_pr_lines = 400
ignore_paths = ["vendor/*", "*.min.js"]

[reviewhawk.labels]
needs_tests = "tests-needed"
```

See the [configuration reference](docs/configuration.md) for check IDs, exact thresholds,
label overrides and optional provider settings.

## FAQ

**Can I use it without an API key?**\
Yes. Leave the Action's `openai-api-key` input empty. In the CLI, `--no-ai` overrides an inherited key.
Enabling AI sends up to 60,000 characters of raw diff to the provider, including ignored paths.
Read [the security policy](SECURITY.md) first.

**Will a high score block merging?**\
The default gate is `never`. Use `--fail-on medium` or `--fail-on high` to exit with code 1 at
the chosen threshold. The Action accepts the corresponding `fail-on` input.
Your branch rules determine whether a failing check blocks a merge.

**Does a green result mean the code is safe?**\
No. These are heuristics over a diff. Keep your tests and human review in place.

**Why is there no comment on a forked PR?**\
The starter workflow only writes a job summary. The optional publishing example skips writes
on fork and Dependabot events to work with read-only tokens.

## Documentation and contributions

[Usage and exit codes](docs/usage.md) · [Configuration](docs/configuration.md) ·
[Architecture](docs/architecture.md) · [Development and releases](docs/development.md)

Found a false positive? Share a small, sanitized patch in a
[bug report](https://github.com/ivesacigegov85-prog/reviewhawk/issues/new/choose).
Read [Contributing](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).
Report security concerns [privately](SECURITY.md).

[Changelog](CHANGELOG.md) · [MIT license](LICENSE)
