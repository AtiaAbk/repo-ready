"""Starter file scaffolder (--fix) for missing open-source readiness files."""

from __future__ import annotations

from datetime import date
from pathlib import Path


def _detect_gitignore(root: Path) -> str:
    sections = [
        "# OS & editor artifacts",
        ".DS_Store",
        "Thumbs.db",
        ".env",
        ".env.*",
    ]
    if (root / "pyproject.toml").exists() or (root / "requirements.txt").exists() or any(root.glob("*.py")):
        sections.extend(
            [
                "",
                "# Python",
                "__pycache__/",
                "*.py[cod]",
                "*.egg-info/",
                ".venv/",
                "venv/",
                "dist/",
                "build/",
                ".pytest_cache/",
            ]
        )
    if (root / "package.json").exists():
        sections.extend(["", "# Node.js", "node_modules/", "dist/", "coverage/"])
    if (root / "go.mod").exists():
        sections.extend(["", "# Go", "bin/", "*.exe", "coverage.out"])
    return "\n".join(sections) + "\n"


def _mit_license(author: str) -> str:
    year = date.today().year
    return (
        f"MIT License\n\nCopyright (c) {year} {author}\n\n"
        'Permission is hereby granted, free of charge, to any person obtaining a copy\n'
        'of this software and associated documentation files (the "Software"), to deal\n'
        'in the Software without restriction, including without limitation the rights\n'
        'to use, copy, modify, merge, publish, distribute, sublicense, and/or sell\n'
        'copies of the Software, and to permit persons to whom the Software is\n'
        'furnished to do so, subject to the following conditions:\n\n'
        'The above copyright notice and this permission notice shall be included in all\n'
        'copies or substantial portions of the Software.\n\n'
        'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR\n'
        'IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,\n'
        'FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE\n'
        'AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER\n'
        'LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,\n'
        'OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE\n'
        'SOFTWARE.\n'
    )


def scaffold_missing(root: Path, *, author: str = "Project Maintainers") -> list[str]:
    """Create missing starter readiness files under *root* without overwriting existing files."""
    if not root.is_dir():
        raise FileNotFoundError(f"Not a directory: {root}")

    created: list[str] = []
    project_name = root.name or "Project"

    def _write_if_missing(rel: str, content: str, *, any_existing: tuple[str, ...] = ()) -> None:
        if any((root / alt).exists() for alt in (rel, *any_existing)):
            return
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        created.append(rel)

    _write_if_missing(
        "README.md",
        f"# {project_name}\n\n"
        f"Describe what **{project_name}** does, how to install it, and how to run it.\n\n"
        "## Quickstart\n\n```bash\n# Add setup and usage commands here\n```\n",
        any_existing=("README.rst", "README.txt", "readme.md"),
    )
    _write_if_missing(
        "LICENSE",
        _mit_license(author),
        any_existing=("LICENSE.md", "LICENSE.txt", "COPYING"),
    )
    _write_if_missing(
        "CONTRIBUTING.md",
        f"# Contributing to {project_name}\n\n"
        "1. Fork the repository and create a branch.\n"
        "2. Make your changes and run the test suite.\n"
        "3. Open a pull request describing what changed.\n",
        any_existing=(".github/CONTRIBUTING.md", "docs/CONTRIBUTING.md"),
    )
    _write_if_missing(
        "CHANGELOG.md",
        f"# Changelog\n\nAll notable changes to {project_name} will be documented in this file.\n\n"
        "## Unreleased\n\n- Initial release.\n",
        any_existing=("CHANGELOG.rst", "CHANGELOG.txt", "NEWS.md"),
    )
    _write_if_missing(
        "CODE_OF_CONDUCT.md",
        "# Code of Conduct\n\n"
        "Be respectful, constructive, and welcoming to all contributors.\n",
        any_existing=(".github/CODE_OF_CONDUCT.md",),
    )
    _write_if_missing(
        "SECURITY.md",
        "# Security Policy\n\n"
        "Please report security vulnerabilities privately via GitHub Security Advisories instead of opening a public issue.\n",
        any_existing=(".github/SECURITY.md",),
    )
    _write_if_missing(".gitignore", _detect_gitignore(root))

    issue_dir = root / ".github" / "ISSUE_TEMPLATE"
    if not (issue_dir.is_dir() and any(issue_dir.iterdir())):
        _write_if_missing(
            ".github/ISSUE_TEMPLATE/bug_report.md",
            "name: Bug report\nabout: Report a bug\n---\n\n### What happened?\n\n### Steps to reproduce\n",
        )
    _write_if_missing(
        ".github/PULL_REQUEST_TEMPLATE.md",
        "## Summary\n\n## Checklist\n\n- [ ] Tests pass locally\n",
        any_existing=(".github/pull_request_template.md", "PULL_REQUEST_TEMPLATE.md"),
    )

    return sorted(created)
