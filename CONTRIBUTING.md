# Contributing to snowflake-rest

Thanks for taking the time to contribute. The project is small and the
maintainer is solo, so a clear PR with tests is the fastest path to merge.

## Development setup

```bash
git clone https://github.com/<your-fork>/snowflake-rest.git
cd snowflake-rest
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Tests run against mocks; no Snowflake account required for the unit suite.

## Pull requests

1. Fork and branch from `main`. Use a descriptive branch name
   (`fix/...`, `feat/...`, `chore/...`, `docs/...`).
2. Keep PRs focused: one logical change per PR. Smaller PRs land faster.
3. Add or update tests for any behaviour change. The existing suite uses
   `pytest` with no extra fixtures.
4. Update `CHANGELOG.md` under `## [Unreleased]` (create the section if it
   doesn't exist), following [Keep a Changelog](https://keepachangelog.com/)
   conventions (Added / Changed / Fixed / Removed).
5. Run `pytest` locally before pushing. CI (`.github/workflows/ci.yml`)
   runs the same suite across Python 3.9-3.13.

## Reporting bugs

When opening an issue, please include:

- `snowflake-rest` version (e.g. `0.1.4`)
- Python version and OS (e.g. Python 3.12 on Ubuntu 24.04, or AWS Lambda
  Python 3.12 runtime)
- Account identifier shape (e.g. `<locator>`, `<locator>.<region>`,
  `<org>-<account>`); redact the actual values
- Minimal code that triggers the bug, with secrets redacted
- Full error message or traceback

## Releasing (maintainer reference)

1. Bump `snowflake_rest/_version.py`.
2. Move `## [Unreleased]` entries to a dated `## [x.y.z]` section.
3. Tag and push: `git tag vx.y.z && git push --tags`.
4. CI publishes to PyPI on tag push (if configured) or run
   `python -m build && twine upload dist/*` manually.
