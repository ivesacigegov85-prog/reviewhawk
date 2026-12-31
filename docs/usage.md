# Usage guide

[README](../README.md) · [Architecture](architecture.md) · [Configuration](configuration.md) · [Development](development.md)

## Start locally

Use Python 3.10 or later. Python 3.11+ also reads TOML. All examples below run from a clone.

```bash
git clone https://github.com/ivesacigegov85-prog/reviewhawk.git
cd reviewhawk
python -m reviewhawk --version
python -m reviewhawk review --diff examples/sample.patch --no-ai
git diff --no-color main...HEAD | python -m reviewhawk review --diff - --no-ai
```

An optional `python -m pip install .` installs the equivalent `reviewhawk` command.
No runtime dependencies are required. Use `--no-ai` to keep analysis local even when
a key is set in the parent shell.

## Save a machine-readable report

```bash
python -m reviewhawk review --diff examples/sample.patch \
  --config examples/reviewhawk.toml --no-ai --format json --output report.json
python -c 'import json; r = json.load(open("report.json", encoding="utf-8")); print(r["risk"]["level"], r["labels"])'
```

| JSON field | Meaning |
| --- | --- |
| `risk` | Object with `level`, integer `points` and ordered `reasons` |
| `labels` | List of suggested label strings |
| `files` | Path, additions, deletions and binary/new/deleted/rename flags per file |
| `findings` | Check ID, severity, path, message and nullable new line number |
| `ai_review` | Optional text or `null` |
| `ai_note` | Explanation of whether the provider ran |

`--format` defaults to `markdown`. Without `--output` the report goes to standard output.
The destination directory must exist. The report is written before the gate is evaluated.

| Exit | Meaning | What to check |
| --- | --- | --- |
| 0 | Completed below the gate, or gate disabled | Read the report |
| 1 | Risk met or exceeded `--fail-on medium` or `--fail-on high` | Inspect the reasons |
| 2 | Invalid arguments or an input, config or output error | Read stderr and check paths |

The default `--fail-on never` is advisory. The sample returns 1 with `--fail-on high`.

## Triage an issue

```bash
python -m reviewhawk triage --title "Crash on save" --body "Traceback attached" --format json
```

The default format is `text`. JSON contains `label`, `confidence` and the nonzero
`scores`. Possible labels are `bug`, `enhancement`, `documentation`, `security` and
`question`. This command classifies English input locally and makes no changes on GitHub.

## Run on GitHub

Start with the [read-only workflow](../README.md#github-actions) or copy
[the comment and label workflow](../examples/reviewhawk.yml) to
`.github/workflows/reviewhawk.yml`. Both use the [Marketplace release](https://github.com/marketplace/actions/reviewhawk-pr-review).
Use a Linux runner with Bash, GitHub CLI and network access to GitHub. Hosted Ubuntu runners
include the CLI. The composite Action reads a pull request event and uses the job token.

| Input | Default | Effect |
| --- | --- | --- |
| `config` | Empty | Relative file path within the checked-out workspace |
| `fail-on` | `never` | Gate on `medium` or `high` |
| `openai-api-key` | Empty | Enables the external review when provided |

| Output | Example |
| --- | --- |
| `report-path` | Absolute Markdown path on this job's runner |
| `risk` | `high` |
| `labels` | `size/S,needs-tests,security-review` |

For repository configuration, check out a trusted revision **before** the Action and add
`config: reviewhawk.toml` under `with`. For example, set `ref: ${{ github.event.pull_request.base.sha }}`
and `persist-credentials: false` on `actions/checkout@v7`. Do not evaluate PR-supplied
expressions as shell code. Pass step outputs through `env` and quote shell variables.

The optional publishing workflow uses write access to maintain one bot comment and
apply labels on same-repository PRs. Fork and Dependabot contributions get a job summary
without write steps. Use `if: always() && steps.review.outputs.report-path != ''` on a report
step that should run after a gate failure. Review [security considerations](../SECURITY.md)
before enabling writes or AI.

## Troubleshooting

- Missing diff on a push event — run the Action on `pull_request`. The CLI works with any local diff.
- Configuration had no effect — verify the path, checkout step and Python version. A missing file uses defaults.
- Unexpected label on an ignored file — exclusions scope checks only. Read [the reference](configuration.md).
- A comment fails with 403 — check job token permissions and repository policy. Keep fork workflows read-only.
