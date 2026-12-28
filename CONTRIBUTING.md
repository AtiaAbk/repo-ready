# Contributing to `repo-ready`

Thanks for helping make `repo-ready` better! Every contribution — bug fixes, new checks, documentation, or tests — is welcome.

## Local Setup

`repo-ready` uses **only the Python standard library**, so setup takes seconds:

```bash
git clone https://github.com/<your-username>/repo-ready.git
cd repo-ready
python3 --version  # 3.10 or newer
```

Run the test suite:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Run the tool on itself:

```bash
PYTHONPATH=src python3 -m repo_ready .
```

## Claiming an Issue

1. Find an open issue (look for [`good first issue`](https://github.com/AtiaAbk/repo-ready/issues?q=is%3Aopen+label%3A%22good+first+issue%22)).
2. Leave a short comment saying you'd like to work on it so two people don't duplicate the work.
3. Keep pull requests small and focused on one issue.

## Adding a New Check

1. Add a `check_<name>(root: Path) -> CheckResult` function in `src/repo_ready/checks.py`.
2. Register it in the `CHECKS` tuple.
3. Add unit tests for both passing and failing cases in `tests/test_repo_ready.py`.
4. Update the table in `README.md` if scoring changes.

## Pull Request Checklist

- [ ] Tests pass locally (`PYTHONPATH=src python3 -m unittest discover -s tests -v`).
- [ ] `PYTHONPATH=src python3 -m repo_ready .` still passes cleanly.
- [ ] Commit messages are short and imperative (e.g., `feat: add Dockerfile check`).
- [ ] No real secrets in tests — use clearly synthetic placeholder strings.
