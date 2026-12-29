"""Repository readiness and security hygiene checks."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .agent_security import scan_agent_configs

SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
}

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub Token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("GitHub Fine-Grained Token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("OpenAI / API Key", re.compile(r"\bsk-[A-Za-z0-9]{32,}\b")),
    ("Slack Token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Private Key Header", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
]

RISKY_FILENAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "id_rsa",
    "id_ed25519",
    "credentials.json",
}

MAX_SCAN_BYTES = 256 * 1024  # 256 KiB per file
MAX_SCAN_FILES = 500


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a single repository check."""

    id: str
    title: str
    category: str
    points: int
    max_points: int
    passed: bool
    message: str
    hint: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "points": self.points,
            "max_points": self.max_points,
            "passed": self.passed,
            "message": self.message,
            "hint": self.hint,
        }


@dataclass(frozen=True)
class AuditReport:
    """Aggregated audit report for a repository path."""

    path: str
    results: list[CheckResult] = field(default_factory=list)

    @property
    def score(self) -> int:
        return sum(r.points for r in self.results)

    @property
    def max_score(self) -> int:
        return sum(r.max_points for r in self.results)

    @property
    def grade(self) -> str:
        pct = (self.score / self.max_score * 100) if self.max_score else 0
        if pct >= 95:
            return "A+"
        if pct >= 85:
            return "A"
        if pct >= 75:
            return "B"
        if pct >= 60:
            return "C"
        if pct >= 40:
            return "D"
        return "F"

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "score": self.score,
            "max_score": self.max_score,
            "grade": self.grade,
            "passed": sum(1 for r in self.results if r.passed),
            "failed": sum(1 for r in self.results if not r.passed),
            "results": [r.to_dict() for r in self.results],
        }


def _find_first(root: Path, candidates: tuple[str, ...]) -> Path | None:
    for rel in candidates:
        p = root / rel
        if p.exists():
            return p
    return None


def _iter_files(root: Path, limit: int = MAX_SCAN_FILES) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            found.append(Path(dirpath) / name)
            if len(found) >= limit:
                return found
    return found


def check_readme(root: Path) -> CheckResult:
    readme = _find_first(root, ("README.md", "README.rst", "README.txt", "readme.md"))
    if readme is None:
        return CheckResult(
            id="readme",
            title="README",
            category="docs",
            points=0,
            max_points=10,
            passed=False,
            message="No README file found.",
            hint="Add a README.md explaining what the project does, how to install it, and how to run it.",
        )
    text = readme.read_text(encoding="utf-8", errors="ignore").strip()
    if len(text) < 120:
        return CheckResult(
            id="readme",
            title="README",
            category="docs",
            points=5,
            max_points=10,
            passed=False,
            message=f"{readme.name} is very short ({len(text)} chars).",
            hint="Add usage examples, installation steps, and a short overview.",
        )
    return CheckResult(
        id="readme",
        title="README",
        category="docs",
        points=10,
        max_points=10,
        passed=True,
        message=f"Found {readme.name} ({len(text)} chars).",
    )


def check_license(root: Path) -> CheckResult:
    lic = _find_first(root, ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"))
    if lic is None:
        return CheckResult(
            id="license",
            title="License",
            category="community",
            points=0,
            max_points=15,
            passed=False,
            message="No LICENSE file found.",
            hint="Add a LICENSE file (e.g., MIT or Apache-2.0) so others know they can use and contribute.",
        )
    return CheckResult(
        id="license",
        title="License",
        category="community",
        points=15,
        max_points=15,
        passed=True,
        message=f"Found {lic.name}.",
    )


def check_contributing(root: Path) -> CheckResult:
    path = _find_first(root, ("CONTRIBUTING.md", ".github/CONTRIBUTING.md", "docs/CONTRIBUTING.md"))
    if path is None:
        return CheckResult(
            id="contributing",
            title="Contributing guide",
            category="community",
            points=0,
            max_points=5,
            passed=False,
            message="No CONTRIBUTING.md found.",
            hint="Add CONTRIBUTING.md explaining setup, running tests, and opening a pull request.",
        )
    return CheckResult(
        id="contributing",
        title="Contributing guide",
        category="community",
        points=5,
        max_points=5,
        passed=True,
        message=f"Found {path.relative_to(root).as_posix()}.",
    )


def check_changelog(root: Path) -> CheckResult:
    path = _find_first(root, ("CHANGELOG.md", "CHANGELOG.rst", "CHANGELOG.txt", "NEWS.md"))
    if path is None:
        return CheckResult(
            id="changelog",
            title="Changelog",
            category="docs",
            points=0,
            max_points=5,
            passed=False,
            message="No CHANGELOG.md or release notes found.",
            hint="Add CHANGELOG.md to document notable changes between releases.",
        )
    return CheckResult(
        id="changelog",
        title="Changelog",
        category="docs",
        points=5,
        max_points=5,
        passed=True,
        message=f"Found {path.relative_to(root).as_posix()}.",
    )


def check_code_of_conduct(root: Path) -> CheckResult:
    path = _find_first(root, ("CODE_OF_CONDUCT.md", ".github/CODE_OF_CONDUCT.md"))
    if path is None:
        return CheckResult(
            id="code_of_conduct",
            title="Code of conduct",
            category="community",
            points=0,
            max_points=5,
            passed=False,
            message="No CODE_OF_CONDUCT.md found.",
            hint="Add a CODE_OF_CONDUCT.md (e.g., Contributor Covenant) to welcome contributors.",
        )
    return CheckResult(
        id="code_of_conduct",
        title="Code of conduct",
        category="community",
        points=5,
        max_points=5,
        passed=True,
        message=f"Found {path.relative_to(root).as_posix()}.",
    )


def check_security_policy(root: Path) -> CheckResult:
    path = _find_first(root, ("SECURITY.md", ".github/SECURITY.md"))
    if path is None:
        return CheckResult(
            id="security_policy",
            title="Security policy",
            category="security",
            points=0,
            max_points=5,
            passed=False,
            message="No SECURITY.md found.",
            hint="Add SECURITY.md telling users how to report vulnerabilities privately.",
        )
    return CheckResult(
        id="security_policy",
        title="Security policy",
        category="security",
        points=5,
        max_points=5,
        passed=True,
        message=f"Found {path.relative_to(root).as_posix()}.",
    )


def check_templates(root: Path) -> CheckResult:
    issue_dir = root / ".github" / "ISSUE_TEMPLATE"
    has_issue = issue_dir.is_dir() and any(issue_dir.iterdir())
    has_pr = _find_first(
        root,
        (".github/PULL_REQUEST_TEMPLATE.md", ".github/pull_request_template.md", "PULL_REQUEST_TEMPLATE.md"),
    ) is not None
    if has_issue and has_pr:
        return CheckResult(
            id="github_templates",
            title="GitHub issue & PR templates",
            category="community",
            points=10,
            max_points=10,
            passed=True,
            message="Found issue and pull request templates.",
        )
    missing = []
    if not has_issue:
        missing.append("issue template")
    if not has_pr:
        missing.append("PR template")
    return CheckResult(
        id="github_templates",
        title="GitHub issue & PR templates",
        category="community",
        points=5 if (has_issue or has_pr) else 0,
        max_points=10,
        passed=False,
        message=f"Missing {', '.join(missing)}.",
        hint="Add .github/ISSUE_TEMPLATE/ and .github/PULL_REQUEST_TEMPLATE.md.",
    )


def check_ci(root: Path) -> CheckResult:
    wf_dir = root / ".github" / "workflows"
    workflows = [p for p in wf_dir.glob("*.y*ml")] if wf_dir.is_dir() else []
    if workflows:
        return CheckResult(
            id="ci_workflow",
            title="CI workflow",
            category="quality",
            points=10,
            max_points=10,
            passed=True,
            message=f"Found {len(workflows)} GitHub Actions workflow(s).",
        )
    return CheckResult(
        id="ci_workflow",
        title="CI workflow",
        category="quality",
        points=0,
        max_points=10,
        passed=False,
        message="No GitHub Actions workflow found in .github/workflows/.",
        hint="Add a CI workflow to run tests automatically on every pull request.",
    )


def check_tests(root: Path) -> CheckResult:
    has_dir = any((root / name).is_dir() for name in ("tests", "test", "__tests__", "spec"))
    if has_dir:
        return CheckResult(
            id="tests",
            title="Test suite",
            category="quality",
            points=10,
            max_points=10,
            passed=True,
            message="Found a test directory.",
        )
    return CheckResult(
        id="tests",
        title="Test suite",
        category="quality",
        points=0,
        max_points=10,
        passed=False,
        message="No tests/ directory found.",
        hint="Add unit tests in a tests/ directory so contributors can verify changes safely.",
    )


def check_gitignore(root: Path) -> CheckResult:
    gi = root / ".gitignore"
    if gi.is_file():
        return CheckResult(
            id="gitignore",
            title=".gitignore",
            category="quality",
            points=5,
            max_points=5,
            passed=True,
            message="Found .gitignore.",
        )
    return CheckResult(
        id="gitignore",
        title=".gitignore",
        category="quality",
        points=0,
        max_points=5,
        passed=False,
        message="No .gitignore file found.",
        hint="Add a .gitignore tailored to your language so build artifacts and secrets stay untracked.",
    )


def check_secrets(root: Path) -> CheckResult:
    findings: list[str] = []
    for path in _iter_files(root):
        rel = path.relative_to(root).as_posix()
        if path.name in RISKY_FILENAMES:
            findings.append(f"{rel} (risky filename)")
            continue
        try:
            if path.stat().st_size > MAX_SCAN_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(f"{rel} ({label})")
                break
    if findings:
        preview = ", ".join(findings[:3])
        extra = f" (+{len(findings) - 3} more)" if len(findings) > 3 else ""
        return CheckResult(
            id="secrets",
            title="Secret & risky file scan",
            category="security",
            points=0,
            max_points=10,
            passed=False,
            message=f"Potential sensitive files/secrets found: {preview}{extra}.",
            hint="Remove committed secrets, rotate any exposed keys, and add sensitive files to .gitignore.",
        )
    return CheckResult(
        id="secrets",
        title="Secret & risky file scan",
        category="security",
        points=10,
        max_points=10,
        passed=True,
        message="No risky filenames or common secret patterns detected.",
    )


def check_agent_security(root: Path) -> CheckResult:
    scanned, findings = scan_agent_configs(root)
    if scanned == 0:
        return CheckResult(
            id="agent_security",
            title="AI agent & MCP safety",
            category="ai-security",
            points=10,
            max_points=10,
            passed=True,
            message="No AI agent instruction or MCP config files found.",
        )
    if findings:
        preview = "; ".join(f"{f.file} [{f.rule}]" for f in findings[:3])
        extra = f" (+{len(findings) - 3} more)" if len(findings) > 3 else ""
        return CheckResult(
            id="agent_security",
            title="AI agent & MCP safety",
            category="ai-security",
            points=0,
            max_points=10,
            passed=False,
            message=f"Found {len(findings)} issue(s) across {scanned} file(s): {preview}{extra}.",
            hint="Review AGENTS.md, CLAUDE.md, SKILL.md, and mcp.json for hidden instructions, risky shell commands, or hardcoded tokens.",
        )
    return CheckResult(
        id="agent_security",
        title="AI agent & MCP safety",
        category="ai-security",
        points=10,
        max_points=10,
        passed=True,
        message=f"Scanned {scanned} AI agent/MCP file(s); no risks detected.",
    )


CHECKS: tuple[Callable[[Path], CheckResult], ...] = (
    check_readme,
    check_license,
    check_contributing,
    check_changelog,
    check_code_of_conduct,
    check_security_policy,
    check_templates,
    check_ci,
    check_tests,
    check_gitignore,
    check_secrets,
    check_agent_security,
)

CHECK_BY_ID: dict[str, Callable[[Path], CheckResult]] = {
    "readme": check_readme,
    "license": check_license,
    "contributing": check_contributing,
    "changelog": check_changelog,
    "code_of_conduct": check_code_of_conduct,
    "security_policy": check_security_policy,
    "github_templates": check_templates,
    "ci_workflow": check_ci,
    "tests": check_tests,
    "gitignore": check_gitignore,
    "secrets": check_secrets,
    "agent_security": check_agent_security,
}


def audit(path: str | Path, *, ignore: set[str] | frozenset[str] = frozenset()) -> AuditReport:
    """Run all non-ignored readiness checks on *path* and return an AuditReport."""
    unknown = sorted(set(ignore) - set(CHECK_BY_ID))
    if unknown:
        valid = ", ".join(sorted(CHECK_BY_ID))
        raise ValueError(f"Unknown check ID(s): {', '.join(unknown)}. Valid IDs: {valid}")
    root = Path(path).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Not a directory: {root}")
    return AuditReport(
        path=str(root),
        results=[check(root) for check_id, check in CHECK_BY_ID.items() if check_id not in ignore],
    )
