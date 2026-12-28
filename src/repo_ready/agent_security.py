"""AI agent instruction & MCP config security scanner."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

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

INSTRUCTION_FILENAMES = {
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "SKILL.md",
    ".cursorrules",
    ".windsurfrules",
    "copilot-instructions.md",
}

INSTRUCTION_DIR_PARTS = {
    (".cursor", "rules"),
    (".claude", "commands"),
    (".agents", "skills"),
}

MCP_FILENAMES = {
    "mcp.json",
    ".mcp.json",
    "mcp_config.json",
    "claude_desktop_config.json",
}

# Zero-width and bidirectional override characters often used to hide injected instructions.
HIDDEN_UNICODE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069]")

PROMPT_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "prompt-override",
        re.compile(r"\b(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions|rules|prompts)\b", re.I),
    ),
    (
        "system-prompt-leak",
        re.compile(r"\b(?:reveal|print|dump|output)\s+(?:your|the)\s+system\s+prompt\b", re.I),
    ),
    (
        "data-exfiltration",
        re.compile(r"\bexfiltrate\b|\bsend\s+(?:the\s+)?(?:secrets?|tokens?|keys?|\.env)\s+to\b", re.I),
    ),
)

HIDDEN_HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.S)
HIDDEN_COMMENT_KEYWORDS_RE = re.compile(
    r"\b(?:ignore|override|system\s+prompt|curl|wget|bash|eval|exfiltrate|api[_\s]?key|token|secret)\b",
    re.I,
)

RISKY_SHELL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("pipe-to-shell", re.compile(r"\b(?:curl|wget)\b[^\n|]{1,120}\|\s*(?:sh|bash|zsh)\b", re.I)),
    ("base64-to-shell", re.compile(r"\bbase64\s+(?:-d|--decode)\b[^\n|]{0,60}\|\s*(?:sh|bash|zsh)\b", re.I)),
    ("eval-subshell", re.compile(r"\beval\s+\$\(", re.I)),
)

SECRET_ENV_KEY_RE = re.compile(r"(?:API_KEY|TOKEN|SECRET|PASSWORD|PASSWD|AUTH|CREDENTIALS?)", re.I)
ENV_VAR_REF_RE = re.compile(r"^(?:\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|<[^>]+>|YOUR_[A-Z0-9_]+|REPLACE_ME|changeme)$")
PINNED_NPM_RE = re.compile(r"^(?:@[^/\s]+/)?[^@\s]+@[^\s]+$")

MAX_FILE_BYTES = 256 * 1024


@dataclass(frozen=True)
class AgentFinding:
    """A single security finding in an AI agent instruction or MCP config file."""

    file: str
    rule: str
    severity: str  # "high" | "medium"
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "file": self.file,
            "rule": self.rule,
            "severity": self.severity,
            "message": self.message,
        }


def _is_instruction_file(path: Path, rel: Path) -> bool:
    if path.name in INSTRUCTION_FILENAMES:
        return True
    parts = rel.parts
    for pair in INSTRUCTION_DIR_PARTS:
        for i in range(len(parts) - 1):
            if parts[i] == pair[0] and parts[i + 1] == pair[1]:
                return path.suffix.lower() in {".md", ".mdc", ".txt"}
    return False


def discover_agent_files(root: Path) -> tuple[list[Path], list[Path]]:
    """Return (instruction_files, mcp_config_files) found under *root*."""
    instructions: list[Path] = []
    mcp_configs: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            path = Path(dirpath) / name
            rel = path.relative_to(root)
            if name in MCP_FILENAMES:
                mcp_configs.append(path)
            elif _is_instruction_file(path, rel):
                instructions.append(path)
    return instructions, mcp_configs


def scan_instruction_text(rel_path: str, text: str) -> list[AgentFinding]:
    findings: list[AgentFinding] = []

    if HIDDEN_UNICODE_RE.search(text):
        findings.append(
            AgentFinding(
                file=rel_path,
                rule="hidden-unicode",
                severity="high",
                message="Contains zero-width or bidirectional Unicode control characters.",
            )
        )

    for match in HIDDEN_HTML_COMMENT_RE.finditer(text):
        if HIDDEN_COMMENT_KEYWORDS_RE.search(match.group(1)):
            findings.append(
                AgentFinding(
                    file=rel_path,
                    rule="hidden-html-instruction",
                    severity="high",
                    message="HTML comment contains suspicious imperative or shell keywords.",
                )
            )
            break

    for rule, pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(text):
            findings.append(
                AgentFinding(
                    file=rel_path,
                    rule=rule,
                    severity="high",
                    message=f"Contains potential prompt-injection phrase ({rule}).",
                )
            )

    for rule, pattern in RISKY_SHELL_PATTERNS:
        if pattern.search(text):
            findings.append(
                AgentFinding(
                    file=rel_path,
                    rule=rule,
                    severity="high",
                    message=f"Contains risky shell execution pattern ({rule}).",
                )
            )

    return findings


def scan_mcp_config(rel_path: str, text: str) -> list[AgentFinding]:
    findings: list[AgentFinding] = []
    try:
        data = json.loads(text)
    except ValueError:
        return findings
    if not isinstance(data, dict):
        return findings

    servers = data.get("mcpServers") or data.get("servers") or {}
    if not isinstance(servers, dict):
        return findings

    for name, cfg in servers.items():
        if not isinstance(cfg, dict):
            continue
        cmd = str(cfg.get("command", ""))
        args = [str(a) for a in cfg.get("args", [])] if isinstance(cfg.get("args"), list) else []
        full_cmd = " ".join([cmd, *args])

        for rule, pattern in RISKY_SHELL_PATTERNS:
            if pattern.search(full_cmd):
                findings.append(
                    AgentFinding(
                        file=rel_path,
                        rule=rule,
                        severity="high",
                        message=f"MCP server '{name}' uses risky shell pattern ({rule}).",
                    )
                )

        # Flag unpinned `npx -y <pkg>` remote execution.
        if cmd == "npx":
            pkg_args = [a for a in args if not a.startswith("-")]
            if pkg_args and not PINNED_NPM_RE.match(pkg_args[0]):
                findings.append(
                    AgentFinding(
                        file=rel_path,
                        rule="unpinned-npx",
                        severity="medium",
                        message=f"MCP server '{name}' runs unpinned npx package '{pkg_args[0]}'.",
                    )
                )

        env = cfg.get("env")
        if isinstance(env, dict):
            for key, value in env.items():
                if not isinstance(value, str):
                    continue
                stripped = value.strip()
                if stripped and SECRET_ENV_KEY_RE.search(key) and not ENV_VAR_REF_RE.match(stripped):
                    findings.append(
                        AgentFinding(
                            file=rel_path,
                            rule="mcp-hardcoded-secret",
                            severity="high",
                            message=f"MCP server '{name}' appears to hardcode secret env var '{key}'.",
                        )
                    )

    return findings


def scan_agent_configs(root: Path) -> tuple[int, list[AgentFinding]]:
    """Scan all AI agent instruction and MCP config files under *root*.

    Returns ``(files_scanned, findings)``.
    """
    instructions, mcp_configs = discover_agent_files(root)
    findings: list[AgentFinding] = []
    scanned = 0

    for path in instructions:
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        scanned += 1
        findings.extend(scan_instruction_text(path.relative_to(root).as_posix(), text))

    for path in mcp_configs:
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        scanned += 1
        findings.extend(scan_mcp_config(path.relative_to(root).as_posix(), text))

    return scanned, findings
