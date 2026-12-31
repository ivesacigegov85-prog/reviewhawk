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
```

## One input, two renderers

1. [The CLI](../reviewhawk/cli.py) reads a UTF-8 patch or standard input.
   [The Action](../action.yml) uses `gh pr diff` and stores the patch in a job-specific directory.
2. [The engine](../reviewhawk/engine.py) loads [configuration](../reviewhawk/config.py).
   [The parser](../reviewhawk/diff.py) groups files into hunks and tracks old and new line numbers.
   Binary files have file metadata but no lines to inspect.
3. [Checks](../reviewhawk/checks.py) turn added lines and file metadata into findings.
   Each finding has a check ID, severity, path, message and optional line number.
4. [Scoring](../reviewhawk/scoring.py) adds points in finding order. PR-wide findings count
   towards the total without being assigned to a file. [Labels](../reviewhawk/labels.py)
   combine file paths, change volume and findings in stable order.
5. [Optional AI review](../reviewhawk/ai.py) receives the first 60,000 characters of the
   original diff, including ignored paths. It cannot change points, labels or the gate.
6. [The renderers](../reviewhawk/report.py) turn the same review into Markdown and JSON.
   [The Action adapter](../reviewhawk/action.py) emits `risk`, `labels` and `report-path`
   before returning the threshold status. This single-pass implementation is in the source
   tree. The existing v0.1.1 tag runs the CLI twice.

[Issue triage](../reviewhawk/triage.py) is independent. It counts keyword matches, gives
title matches double weight, and breaks ties in rule order. Confidence is the winning
weight divided by the sum of matched weights. An unmatched issue returns `question` at 0.0.

## Worked example

The [example diff](../examples/sample.patch) has a marker (+3), a print (+10), a
possible credential (+40), a binary file (+5) and a missing test (+15). That makes
**73 points**. The two file scores are 53 and 5. The remaining 15 apply to the entire PR.
See the [full report](../examples/sample-report.md) and [weight table](configuration.md#checks-and-scoring).

## Limits

The parser handles common Git unified diffs. It does not reconstruct full files, execute
tests or infer program semantics. A clean report can miss a bug. A legitimate diagnostic
print can trigger a warning. Review the original lines before acting on any suggestion.
See the [security policy](../SECURITY.md) before enabling a remote provider.
