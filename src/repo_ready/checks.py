"""Repository readiness and security hygiene checks."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from urllib.parse import unquote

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
    ("Anthropic API Key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("OpenAI / API Key", re.compile(r"\bsk-[A-Za-z0-9]{32,}\b")),
    ("Stripe Live Key", re.compile(r"\bsk_live_[0-9a-zA-Z]{24,}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Slack Token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Private Key Header", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
]

RISKY_FILENAMES = {
    ".env",
    ".env.local",
    ".env.production",
    ".env.staging",
    ".env.development",
    "id_rsa",
    "id_ed25519",
    "id_dsa",
    "credentials.json",
    "client_secret.json",
    "service-account.json",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "private.key",
    "server.key",
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".pgpass",
}

RISKY_EXTENSIONS = {".p12", ".pfx"}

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
    findings: tuple[dict[str, object], ...] = ()

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "points": self.points,
            "max_points": self.max_points,
            "passed": self.passed,
            "message": self.message,
            "hint": self.hint,
        }
        if self.findings:
            payload["findings"] = list(self.findings)
        return payload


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
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if not r.passed)

    @property
    def percentage(self) -> float:
        return (self.score / self.max_score * 100) if self.max_score else 0.0

    @property
    def grade(self) -> str:
        pct = self.percentage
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
            "passed": self.passed,
            "failed": self.failed,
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


# Inline Markdown link destinations, including images, optional titles, and
# angle-bracket destinations (which can contain spaces).
_MARKDOWN_LINK = re.compile(
    r"""(?<!\\)\[(?:\\.|[^\[\]\\\n]|\[[^\[\]\n]*\])*\]\(\s*(?:<([^<>\n]+)>|((?:\\[()]|[^()\s\\]|\([^()\n]*\))+))"""
    r"""(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?\s*\)"""
)
_MARKDOWN_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_URI_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def _broken_readme_links(root: Path, text: str) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    root = root.resolve()
    fence = ""
    for line_number, line in enumerate(text.splitlines(), 1):
        marker = _MARKDOWN_FENCE.match(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = ""
            continue
        if marker:
            fence = marker[1]
            continue
        # Do not treat Markdown examples inside inline code as links.
        line = re.sub(r"(`+).*?\1", "", line)
        for match in _MARKDOWN_LINK.finditer(line):
            target = match[1] or match[2]
            if target.startswith(("#", "/")) or _URI_SCHEME.match(target):
                continue
            # Ignore fragments and query strings; percent-encoded filename
            # characters are decoded only after these delimiters are stripped.
            path = unquote(re.split(r"[?#]", target, maxsplit=1)[0])
            path = re.sub(r"\\([()])", r"\1", path)
            if not path:
                continue
            try:
                destination = (root / path).resolve()
                exists = destination.is_relative_to(root) and destination.exists()
            except (OSError, RuntimeError, ValueError):
                exists = False
            if not exists:
                findings.append(
                    {
                        "line": line_number,
                        "rule": "broken-readme-link",
                        "label": "broken relative link",
                        "severity": "low",
                        "message": f"Relative link target '{target}' does not exist within the repository.",
                    }
                )
    return findings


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
    raw_text = readme.read_text(encoding="utf-8", errors="ignore")
    text = raw_text.strip()
    if readme.suffix.lower() == ".md":
        findings = _broken_readme_links(root, raw_text)
        if findings:
            for finding in findings:
                finding["file"] = readme.name
            details = " ".join(str(f["message"]) for f in findings[:3])
            if len(findings) > 3:
                details += f" (+{len(findings) - 3} more)"
            return CheckResult(
                id="readme",
                title="README",
                category="docs",
                points=5,
                max_points=10,
                passed=False,
                message=f"{readme.name} has {len(findings)} broken relative link(s). {details}",
                hint="Update links to point to existing files or directories in the repository.",
                findings=tuple(findings),
            )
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
    alt_ci = _find_first(
        root,
        (".gitlab-ci.yml", ".circleci/config.yml", "azure-pipelines.yml", "Jenkinsfile"),
    )
    if alt_ci is not None:
        return CheckResult(
            id="ci_workflow",
            title="CI workflow",
            category="quality",
            points=10,
            max_points=10,
            passed=True,
            message=f"Found CI configuration ({alt_ci.relative_to(root).as_posix()}).",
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
    test_cfg = _find_first(
        root,
        ("pytest.ini", "vitest.config.ts", "vitest.config.js", "jest.config.js", "jest.config.ts"),
    )
    if test_cfg is not None:
        return CheckResult(
            id="tests",
            title="Test suite",
            category="quality",
            points=10,
            max_points=10,
            passed=True,
            message=f"Found test configuration ({test_cfg.name}).",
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


def _find_active_git_hooks(root: Path) -> list[dict[str, object]]:
    hooks_dir = root / ".git" / "hooks"
    if not hooks_dir.is_dir():
        return []
    hooks: list[dict[str, object]] = []
    for entry in sorted(hooks_dir.iterdir()):
        if entry.is_file() and not entry.name.endswith(".sample"):
            rel = entry.relative_to(root).as_posix()
            hooks.append(
                {
                    "file": rel,
                    "rule": "active-git-hook",
                    "label": "active git hook",
                    "severity": "high",
                    "line": 1,
                    "message": f"Active Git hook script '{entry.name}' executes automatically on git actions.",
                }
            )
    return hooks


def check_secrets(
    root: Path,
    *,
    extra_patterns: Iterable[tuple[str, re.Pattern[str]]] = (),
) -> CheckResult:
    patterns = [*SECRET_PATTERNS, *extra_patterns]
    findings: list[dict[str, object]] = _find_active_git_hooks(root)

    for path in _iter_files(root):
        rel = path.relative_to(root).as_posix()
        if path.name in RISKY_FILENAMES or path.suffix.lower() in RISKY_EXTENSIONS:
            findings.append(
                {
                    "file": rel,
                    "rule": "risky-filename",
                    "label": "risky filename",
                    "severity": "high",
                    "line": 1,
                    "message": f"Risky sensitive file '{rel}' should not be committed.",
                }
            )
            continue
        try:
            if path.stat().st_size > MAX_SCAN_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for label, pattern in patterns:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                findings.append(
                    {
                        "file": rel,
                        "rule": label.lower().replace(" ", "-").replace("/", "-"),
                        "label": label,
                        "severity": "high",
                        "line": line,
                        "message": f"Detected {label} at {rel}:{line}.",
                    }
                )

    if findings:
        labels = []
        for f in findings[:3]:
            loc = f"{f['file']}:{f['line']}" if f.get("line") else str(f["file"])
            labels.append(f"{loc} ({f.get('label', f['rule'])})")
        preview = ", ".join(labels)
        extra = f" (+{len(findings) - 3} more)" if len(findings) > 3 else ""
        return CheckResult(
            id="secrets",
            title="Secret & risky file scan",
            category="security",
            points=0,
            max_points=10,
            passed=False,
            message=f"Potential sensitive files/secrets found: {preview}{extra}.",
            hint="Remove committed secrets, rotate any exposed keys, inspect active git hooks, and update .gitignore.",
            findings=tuple(findings),
        )
    return CheckResult(
        id="secrets",
        title="Secret & risky file scan",
        category="security",
        points=10,
        max_points=10,
        passed=True,
        message="No risky filenames, active git hooks, or common secret patterns detected.",
    )


def check_agent_security(
    root: Path,
    *,
    allowlist: Iterable[str] = (),
) -> CheckResult:
    scanned, findings = scan_agent_configs(root, allowlist=allowlist)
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
        preview = "; ".join(
            f"{f.file}:{f.line} [{f.rule}]" if f.line else f"{f.file} [{f.rule}]"
            for f in findings[:3]
        )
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
            findings=tuple(f.to_dict() for f in findings),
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

CHECK_DESCRIPTIONS: dict[str, str] = {
    "readme": "README presence, minimum length (>=120 chars), and relative Markdown links.",
    "license": "Presence of LICENSE, LICENSE.md, LICENSE.txt, or COPYING.",
    "contributing": "Presence of CONTRIBUTING.md guide.",
    "changelog": "Presence of CHANGELOG.md or release notes.",
    "code_of_conduct": "Presence of CODE_OF_CONDUCT.md.",
    "security_policy": "Presence of SECURITY.md vulnerability reporting guide.",
    "github_templates": "Presence of GitHub issue and pull request templates.",
    "ci_workflow": "CI configuration (.github/workflows, GitLab, CircleCI, Azure, Jenkins).",
    "tests": "Test suite directory or test runner configuration.",
    "gitignore": "Presence of .gitignore file.",
    "secrets": "Risky filenames, active .git/hooks scripts, and common secret patterns.",
    "agent_security": "Prompt injection, hidden instructions, risky shell, and MCP config audit.",
}


def audit(
    path: str | Path,
    *,
    ignore: set[str] | frozenset[str] = frozenset(),
    trusted_mcp_packages: Iterable[str] = (),
    extra_secret_patterns: Iterable[tuple[str, re.Pattern[str]]] = (),
) -> AuditReport:
    """Run all non-ignored readiness checks on *path* and return an AuditReport."""
    unknown = sorted(set(ignore) - set(CHECK_BY_ID))
    if unknown:
        valid = ", ".join(sorted(CHECK_BY_ID))
        raise ValueError(f"Unknown check ID(s): {', '.join(unknown)}. Valid IDs: {valid}")
    root = Path(path).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Not a directory: {root}")

    results: list[CheckResult] = []
    for check_id, check in CHECK_BY_ID.items():
        if check_id in ignore:
            continue
        if check_id == "secrets":
            results.append(check_secrets(root, extra_patterns=extra_secret_patterns))
        elif check_id == "agent_security":
            results.append(check_agent_security(root, allowlist=trusted_mcp_packages))
        else:
            results.append(check(root))

    return AuditReport(path=str(root), results=results)
