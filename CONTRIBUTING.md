# Contributing to ReviewHawk

Thanks for helping maintainers everywhere save review time.

## Getting started

ReviewHawk's core uses only the Python 3.10+ standard library, so setup
is just a clone:

```bash
git clone https://github.com/ivesacigegov85-prog/reviewhawk.git
cd reviewhawk
python -m unittest discover -s tests -v
```

## Making changes

1. Fork the repo and create a topic branch.
2. Keep modules small and typed; add docstrings to public functions.
3. Add or update tests for every behavior change — a new check needs a
   test that triggers it and one that shows a clean line does not.
4. Run the full suite before opening a PR:
   `python -m unittest discover -s tests -v`
5. Describe the change and its motivation in the PR. ReviewHawk will
   review its own PRs — a clean report is appreciated but not required.

## Reporting false positives

Heuristic checks will sometimes misfire. When they do, open an issue
with the smallest diff snippet that reproduces the false positive
(never paste a real secret — redact it first). False-positive reports
are treated as bugs.

## Suggesting new checks

Open an issue describing: the pattern, why it matters in review, an
example diff, and how often you expect it to misfire. Checks that
cannot explain their finding in one sentence probably don't belong.

## Code of conduct

Be kind and constructive. Harassment of any kind is not tolerated.
