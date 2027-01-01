# Development and releases

[README](../README.md) · [Usage](usage.md) · [Architecture](architecture.md) · [Configuration](configuration.md)

## Local setup

Start in the repository root with Python 3.12 for tooling. The CLI and unit tests also run on Python 3.10+ without a tool installation.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m pylint reviewhawk
mypy
python -W error -m coverage run -m unittest discover -s tests -v
python -m coverage report
python -m reviewhawk review --diff examples/sample.patch --no-ai
python -m build
```

In PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.
Use `ruff format .` to apply formatting. Rerun all checks after changes.
The distribution reads its version from [reviewhawk/__init__.py](../reviewhawk/__init__.py).

## Test strategy

- Tests use `unittest`, temporary directories and mock HTTP responses. No provider keys are required.
- The example report doubles as a snapshot. To regenerate it, unset `OPENAI_API_KEY` and run
  `python -m reviewhawk review --diff examples/sample.patch --output examples/sample-report.md`
  from a clean checkout with no local TOML. Review the diff before committing.
- The [CI workflow](../.github/workflows/ci.yml) tests Python 3.10–3.15 on Linux and 3.12 on Windows.
  On 3.10, tests that require the standard-library TOML parser skip. CI treats warnings as errors.
  Python 3.12 must cover 100% of statements and branches. See [release measurements](quality.md).
- The quality job builds both archives, reruns the suite in the extracted source distribution
  and exercises the installed wheel away from the checkout. A read-only PR job checks that
  the local composite Action returns consistent risk and label outputs across formats.
- After modifying workflows, run `actionlint` and check the [copyable example](../examples/reviewhawk.yml).
  The publishing workflow must use a trusted release. Keep optional keys out of PR test jobs.

## Release checklist for maintainers

1. Choose the next `MAJOR.MINOR.PATCH` version. Increment patch for fixes, minor for compatible
   features, and major for breaking changes. During 0.x, document all compatibility changes
   and use a minor bump for breaking work.
2. On a release branch, update `__version__` and move the [Unreleased notes](../CHANGELOG.md)
   into a dated section. Keep examples on a published version until the new tag is available.
3. Review `action.yml` inputs, outputs, name, description, icon and color. Confirm the categories
   on the [Marketplace listing](https://github.com/marketplace/actions/reviewhawk-pr-review).
4. Run the commands above and install the wheel from `dist/` in a clean virtual environment.
   Check `reviewhawk --version` and the sample report. Wait for all PR checks and maintainer approval.
5. After merge, create a new immutable `vMAJOR.MINOR.PATCH` tag on the reviewed commit.
   Use [the release template](../.github/RELEASE_TEMPLATE.md) and verify the generated notes
   against [the release categories](../.github/release.yml). Do not move an existing tag.
6. Publish the approved release to Marketplace, verify its displayed version and open
   a follow-up PR to advance README and workflow references. Smoke-test with a fresh PR.

No publishing step is part of the normal CI workflow. See [Contributing](../CONTRIBUTING.md).
