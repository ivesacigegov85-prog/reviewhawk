# Contributing to ReviewHawk

Thank you for helping other maintainers review their work. Start with a small example
that makes the expected behavior easy to see.

1. Search [existing issues](https://github.com/ivesacigegov85-prog/reviewhawk/issues).
   Include a minimal synthetic diff, command, runtime version and expected output in a bug report.
   For a private report, follow [SECURITY.md](SECURITY.md).
2. Fork the repository, create a branch from `main` and follow the [development guide](docs/development.md).
3. Add a regression test first. For a new check, include a positive case, a near miss and a disabled case.
   Document its ID, points and effect on labels in the [configuration reference](docs/configuration.md).
4. Keep the runtime standard-library-only. Mock all provider calls. Never include production keys or real private patches.
5. Run formatting, type checks, coverage and the CLI smoke test. Update examples and the
   [changelog](CHANGELOG.md) when behavior changes.
6. Open a pull request against `main`. Summarize what changed, why, and how to verify it.
   Describe any compatibility or permission changes.

Reviewers may ask for a smaller reproduction or a clearer explanation of false positives.
Please follow the [Code of Conduct](CODE_OF_CONDUCT.md) throughout the discussion.

[Back to the README](README.md)
