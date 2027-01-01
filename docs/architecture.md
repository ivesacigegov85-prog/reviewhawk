# How a review works

[README](../README.md) · [Usage](usage.md) · [Configuration](configuration.md) · [Development](development.md)

ReviewHawk analyzes text. It never needs to import the source code from a pull request.
A checkout is only necessary when a workflow reads a configuration file from the repository.

```mermaid
flowchart LR
  CLI[CLI] --> A[analyze]
  PR[Action adapter] --> A
  A --> P[Unified diff parser]
  P --> C[Heuristic checks]
  C --> R[Risk score]
  C --> L[Labels]
  A -. optional .-> AI[Provider]
  R --> O[Review]
  L --> O
  AI --> O
  O --> M[Markdown]
  O --> J[JSON]
  O --> S[SARIF]
```

## One analysis, three formats

1. [The CLI](../reviewhawk/cli.py) reads a UTF-8 patch or standard input.
   [The Action](../action.yml) uses `gh pr diff` and stores the patch in a job-specific directory.
2. [The engine](../reviewhawk/engine.py) loads [configuration](../reviewhawk/config.py).
   [The parser](../reviewhawk/diff.py) groups files into hunks and tracks old and new line numbers.
   It consumes hunk ranges before interpreting file headers, decodes Git's quoted path bytes,
   and scans lines without materializing a second list of the input. Binary files carry metadata only.
3. [Checks](../reviewhawk/checks.py) turn added lines and file metadata into findings.
   Each finding has a check ID, severity, path, message and optional line number.
4. [Scoring](../reviewhawk/scoring.py) adds points in finding order. PR-wide findings count
   towards the total without being assigned to a file. [Labels](../reviewhawk/labels.py)
   combine file paths, change volume and findings in stable order.
5. [Optional AI review](../reviewhawk/ai.py) checks the outgoing text for possible credentials,
   including in context and deletions. The engine skips the request if either side of a path
   matches an ignore pattern. AI output cannot change points, labels or the gate.
6. [Markdown and JSON](../reviewhawk/report.py) and [SARIF](../reviewhawk/sarif.py)
   share the same findings. The [Action adapter](../reviewhawk/action.py) writes all reports
   and outputs before returning the threshold status. The CLI requests only one format.

[Issue triage](../reviewhawk/triage.py) counts English and Simplified Chinese keyword matches, gives
title matches double weight, and breaks ties in rule order. Confidence is the winning
weight divided by the sum of matched weights. An unmatched issue returns `question` at 0.0.

## Worked example

The [example diff](../examples/sample.patch) has a marker (+3), a print (+10), a
possible credential (+40), a binary file (+5) and a missing test (+15). That makes
**73 points**. The two file scores are 53 and 5. The remaining 15 apply to the entire PR.
See the [full report](../examples/sample-report.md) and [weight table](configuration.md#checks-and-scoring).

## Limits

The parser handles common two-way Git and plain unified diffs. It rejects combined merge
diffs. Truncated hunks may produce partial results. It does not reconstruct full files, execute
tests or infer program semantics. A clean report can miss a bug. A legitimate diagnostic
print can trigger a warning. Review the original lines before acting on any suggestion.
See the [security policy](../SECURITY.md) before enabling a remote provider.
