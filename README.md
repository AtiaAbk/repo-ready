# repo-ready

[![CI](https://github.com/AtiaAbk/repo-ready/actions/workflows/ci.yml/badge.svg)](https://github.com/AtiaAbk/repo-ready/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](pyproject.toml)

A **zero-dependency Python CLI** that audits any GitHub repository for **open-source readiness**, **community health**, and **basic security hygiene** — and gives you a score (`0–100`), grade (`A+` to `F`), and actionable checklist.

---

## Why `repo-ready`?

Before opening a project to contributors, it is easy to miss a `CONTRIBUTING.md`, a PR template, CI tests, or accidentally commit a `.env` file or API key. `repo-ready` checks all of those in under a second with zero external packages to install.

## Features

- **100% Python standard library** — runs anywhere with Python 3.10+.
- **3 output formats:** `text`, `json`, and `markdown` (great for PR comments!).
- **CI-ready:** use `--fail-under SCORE` to fail a workflow when hygiene drops.
- **Security hygiene:** flags risky filenames (`.env`, `id_rsa`, `credentials.json`) and common secret patterns (AWS keys, GitHub tokens, OpenAI keys, Slack tokens, private key headers).

## Quickstart

```bash
git clone https://github.com/AtiaAbk/repo-ready.git
cd repo-ready
pip install -e .

# Audit the current directory
repo-ready .

# Audit another repo and output Markdown
repo-ready /path/to/your-repo --format markdown

# Fail in CI if score is below 80
repo-ready . --fail-under 80

# Or run without installing
PYTHONPATH=src python3 -m repo_ready .
```

## Example Output

```text
repo-ready audit: /path/to/repo-ready
Score: 100/100  (Grade: A+)
------------------------------------------------------------
[PASS] README                        15/15  Found README.md (2410 chars).
[PASS] License                       15/15  Found LICENSE.
[PASS] Contributing guide            10/10  Found CONTRIBUTING.md.
[PASS] Code of conduct                5/5   Found CODE_OF_CONDUCT.md.
[PASS] Security policy                5/5   Found SECURITY.md.
[PASS] GitHub issue & PR templates   10/10  Found issue and pull request templates.
[PASS] CI workflow                   10/10  Found 1 GitHub Actions workflow(s).
[PASS] Test suite                    10/10  Found a test directory.
[PASS] .gitignore                     5/5   Found .gitignore.
[PASS] Secret & risky file scan      15/15  No risky filenames or common secret patterns detected.
```

## What It Checks

| Check | Points | Category |
| :--- | :---: | :--- |
| `README.md` (present & non-trivial) | 15 | docs |
| `LICENSE` | 15 | community |
| `CONTRIBUTING.md` | 10 | community |
| `CODE_OF_CONDUCT.md` | 5 | community |
| `SECURITY.md` | 5 | security |
| Issue & PR templates (`.github/`) | 10 | community |
| GitHub Actions CI workflow | 10 | quality |
| Test directory (`tests/`, `test/`, etc.) | 10 | quality |
| `.gitignore` | 5 | quality |
| Secret & risky file scan | 15 | security |

## Contributing

Contributions are very welcome! Check out the [good first issues](https://github.com/AtiaAbk/repo-ready/issues?q=is%3Aopen+is%3Aissue+label%3A%22good+first+issue%22) and read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## License

[MIT](LICENSE) — created by [Atia Oishe (@AtiaAbk)](https://github.com/AtiaAbk).
