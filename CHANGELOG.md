# Changelog

All notable changes to `repo-ready` will be documented in this file.

## Unreleased

- Added localhost visual software Web UI (`--ui`, `--port`, `--no-browser`, and Windows double-click launcher `Start_repo-ready_UI.bat`) with native folder picker, plain-English toggles, safety verdict banner, score gauge, dark mode, auto-fix modal, and 1-click exports.
- Added remote GitHub repository ZIP scanning (`repo-ready https://github.com/owner/repo`), `--interactive` mode, and standalone `.pyz` builder (`scripts/build_pyz.py`).
- Added HTML, SARIF v2.1.0, and SVG badge output formats plus `--out`, `--fix` starter scaffolding, `--list-checks`, and `.repo-ready.json` config support.
- Expanded AI agent & MCP checks with line numbers, masked snippets, PowerShell payload rules, Markdown exfiltration/script detection, raw shell / broad path / insecure URL / SSRF checks, and `uvx` pinning.
- Expanded secret/hook scanning (active `.git/hooks/`, line numbers, Anthropic/Google/Stripe patterns, additional risky filenames) and non-GitHub CI/test config detection.
- Added composite GitHub Action (`action.yml`) and `.pre-commit-hooks.yaml`.
- Added `changelog` check (`CHANGELOG.md`, `CHANGELOG.rst`, `CHANGELOG.txt`, `NEWS.md`) while keeping total scoring at 100 points.
- Added `--ignore` flag to skip specific check IDs (PR #6).
- Added AI agent config & MCP security scanner with `--agent-only` mode (PR #5).
