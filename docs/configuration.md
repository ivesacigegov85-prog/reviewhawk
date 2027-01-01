# Configuration reference

[README](../README.md) · [Usage](usage.md) · [Architecture](architecture.md) · [Development](development.md)

Use `--config path/to/file.toml` or put `reviewhawk.toml` in the CLI's current directory.
In the Action, explicitly set `config` and check out the file. An explicitly named file
must exist. If no path is supplied, a missing default file selects the built-in settings.
Python 3.10 uses defaults. Python 3.11+ reads TOML. The settings can live
inside `[reviewhawk]` or at the root. If both are present, the table wins.

```toml
[reviewhawk]
max_line_length = 120
large_pr_lines = 500
ignore_paths = ["vendor/*", "*.min.js"]
disabled_checks = ["todo-marker"]

[reviewhawk.labels]
size_s = "size/S"
size_m = "size/M"
size_l = "size/L"
size_xl = "size/XL"
needs_tests = "needs-tests"
security_review = "security-review"
documentation = "documentation"
dependencies = "dependencies"
ci = "ci"
```

| Setting | Type | Default | Meaning |
| --- | --- | --- | --- |
| `max_line_length` | Integer | 120 | Flag added lines strictly longer than this |
| `large_pr_lines` | Integer | 500 | Flag totals strictly above this many additions plus deletions |
| `ignore_paths` | Array of strings | `[]` | Python `fnmatch` patterns for files excluded from checks |
| `disabled_checks` | Array of strings | `[]` | Exact check IDs to skip |
| `labels` | Table | Names shown above | Override individual known keys |

Thresholds must be non-negative integers. Both arrays require non-empty strings.
Patterns match Git paths case-sensitively on every OS. Ignored paths remain in file totals
and affect path and size labels. If an old or new path is ignored, the whole review stays local.
Check IDs are case sensitive. Unknown label keys have no effect. Known labels must be printable,
non-empty strings without commas because the Action joins them with commas.

## Checks and scoring

| ID | Signal | Points | Cap across the PR |
| --- | --- | ---: | ---: |
| `possible-secret` | Credential-like value or key material | 40 | — |
| `deleted-tests` | Deleted test file | 25 | — |
| `missing-tests` | Source changes without edits to a surviving test file | 15 | — |
| `large-pr` | Total over the configured threshold | 15 | — |
| `debug-print` | Debugger or diagnostic output | 10 | 30 |
| `binary-file` | Binary change | 5 | — |
| `todo-marker` | TODO, FIXME, HACK or XXX | 3 | 9 |
| `long-line` | Added line over the configured length | 1 | 10 |

Risk is cumulative with no overall ceiling. Higher totals call for closer review.
**Low** covers 0–19 points, **medium** covers 20–49 and **high** starts at 50.
Size labels use all additions plus deletions. S covers 0–49, M covers 50–199,
L covers 200–499 and XL starts at 500. These boundaries are fixed. The
`large_pr_lines` setting only affects the `large-pr` finding.

## Optional external review

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | Unset | Enable the provider in the CLI |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Base URL for the chat completions endpoint |
| `REVIEWHAWK_MODEL` | `gpt-4o-mini` | Provider model identifier |

The CLI's `--no-ai` takes precedence. In the Action, use the `openai-api-key` input
with a repository secret. The provider receives complete lines within the first 60,000
characters of the raw patch. Suspected credentials in that text skip the request, even if
the corresponding local check is disabled. Use an HTTPS base URL without credentials,
queries or fragments. For local development, HTTP is allowed on `localhost`, `127.0.0.1` and `::1`.
The network timeout defaults to 60 seconds. Replies above 1 MiB, malformed replies and network
errors result in a note and a local review. Read [SECURITY.md](../SECURITY.md).

See [example TOML](../examples/reviewhawk.toml) and the [Action inputs and outputs](usage.md#run-on-github).
