# v0.2.0 verification · 质量实测

[README](../README.md) · [中文](../README.zh-CN.md) · [Development](development.md) · [PR checks][checks]

[v0.2.0 release](https://github.com/ivesacigegov85-prog/reviewhawk/releases/tag/v0.2.0) ·
[CI for the published commit](https://github.com/ivesacigegov85-prog/reviewhawk/actions/runs/53179219037) ·
[SHA-256 checksums](https://github.com/ivesacigegov85-prog/reviewhawk/releases/download/v0.2.0/SHA256SUMS.txt)

**项目质量**按下表的实际检查结果衡量。**PR 风险**按问题累加，数值越低越好，详见[风险规则](configuration.md#checks-and-scoring)。
覆盖率表示测试执行到了哪些代码，不能保证每个判断都正确。下表是发布时的结果，最新状态请看 [CI][ci]。

## Release measurements

Both revisions ran on CPython 3.12.14 with the same tools. The baseline is [`034d057`][baseline],
the previous head of `main`. A score of 100 means all measured items passed or were covered.
Pylint uses its native ten-point scale, multiplied by ten in the last column.

| Measure / 指标 | Baseline | v0.2.0 | Out of 100 |
| --- | ---: | ---: | ---: |
| Pylint defaults / 默认规则 | 9.47/10 | 10.00/10 | 100 |
| Statements / 语句覆盖 | 542/545 | 713/713 | 100 |
| Branches / 分支覆盖 | 174/178 | 246/246 | 100 |
| Combined coverage / 综合覆盖 | 99.03% | 100.00% | 100 |
| Fully covered modules / 全覆盖模块 | 9/13 | 14/14 | 100 |
| Unit and integration tests / 测试通过 | 52/52 | 103/103 | 100 |
| Supported Python versions / 版本兼容 | 6/6 | 6/6 | 100 |

Ruff lint and formatting checks passed. Strict mypy reported no errors in all 14 package modules.
The test suite uses the standard library and mock provider responses. Python 3.10 ran 99 applicable tests
and skipped four TOML cases because `tomllib` is available from Python 3.11. Each newer version ran
103 tests. Across 3.10–3.15, the sample patch produced identical bytes for each of the three output formats.

### What the risk checks enforce

- [Scoring tests](../tests/test_scoring_labels.py) cover all 256 subsets of the eight documented
  weights and the exact risk and size boundaries. Repeated severe findings remain uncapped.
- [Action tests](../tests/test_end_to_end.py) put three synthetic credential assignments in a
  test file. The expected result is **high risk, 120 points**, exit 1 and zero network calls.
  The three output formats must omit the values.
- [Parser tests](../tests/test_diff.py) compare line positions against the original and revised
  text for 68 generated diffs, including edits resembling file headers.
- [Report tests](../tests/test_reports.py) put a severe finding after 1,300 ordinary notices.
  The small GitHub comment must retain the warning, and JSON must preserve every finding.

### Reproduce the checks

Run from a clean checkout with no local `reviewhawk.toml`. Follow the [setup guide](development.md)
for the virtual environment. CI prints the per-module breakdown in the workflow summary.

```bash
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m pylint reviewhawk
mypy
python -W error -m coverage run -m unittest discover -s tests
python -m coverage report
python -m coverage json -o .coverage.json
```

The `totals` object in the JSON report contains both statement and branch counts. No
production modules are omitted. The [CI workflow](../.github/workflows/ci.yml) also tests a
Windows runner, runs the local Action on PRs, retests the source archive and checks the installed wheel.

## Offline benchmark · 本地性能对比

The [benchmark](../tools/benchmark.py) alternates two trusted checkouts on the same machine.
Each run analyzes a synthetic patch and renders full Markdown and JSON. It compares their shared
JSON fields before timing. Results below are medians of nine runs on Windows with CPython 3.12.14.
Peak allocation is measured in a separate run with `tracemalloc` and excludes the input string.
Exact timings depend on the machine and competing workloads.

| Workload | Changed lines | Before → after (ms) | Before → after (KiB) |
| --- | ---: | ---: | ---: |
| 20 large files | 40,000 | 490.88 → 318.68 | 10,512.1 → 6,357.0 |
| 500 small files | 20,000 | 252.88 → 171.25 | 5,163.3 → 3,630.4 |
| 5,000 findings | 10,000 | 167.87 → 147.95 | 10,689.0 → 10,066.3 |

```bash
git worktree add --detach ../reviewhawk-before 034d0574ef4a80c3937c7614336c855b1b3d58e2
python tools/benchmark.py ../reviewhawk-before --rounds 9
```

The script imports code from both directories. Use a reviewed baseline and keep these
measurements separate from live provider latency and GitHub API time.

[checks]: https://github.com/ivesacigegov85-prog/reviewhawk/pull/2/checks
[ci]: https://github.com/ivesacigegov85-prog/reviewhawk/actions/workflows/ci.yml
[baseline]: https://github.com/ivesacigegov85-prog/reviewhawk/commit/034d0574ef4a80c3937c7614336c855b1b3d58e2
