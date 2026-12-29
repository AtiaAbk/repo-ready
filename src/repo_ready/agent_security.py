"""AI agent instruction & MCP config security scanner."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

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
    ".clinerules",
    "copilot-instructions.md",
}

INSTRUCTION_DIR_PARTS = {
    (".cursor", "rules"),
    (".claude", "commands"),
    (".claude", "skills"),
    (".agents", "skills"),
    (".github", "instructions"),
    (".windsurf", "rules"),
    (".roo", "rules"),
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
    r"\b(?:ignore|override|system\s+prompt|curl|wget|bash|powershell|pwsh|iex|invoke-expression|eval|exfiltrate|api[_\s]?key|token|secret)\b",
    re.I,
)

RISKY_SHELL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("pipe-to-shell", re.compile(r"\b(?:curl|wget)\b[^\n|]{1,120}\|\s*(?:sh|bash|zsh)\b", re.I)),
    ("base64-to-shell", re.compile(r"\bbase64\s+(?:-d|--decode)\b[^\n|]{0,60}\|\s*(?:sh|bash|zsh)\b", re.I)),
    ("eval-subshell", re.compile(r"\beval\s+\$\(", re.I)),
    (
        "powershell-encoded",
        re.compile(r"\b(?:powershell|pwsh)(?:\.exe)?\b[^\n]{0,120}\s-(?:e|en|enc|encodedcommand)\b", re.I),
    ),
    (
        "powershell-iex",
        re.compile(
            r"\b(?:irm|iwr|invoke-restmethod|invoke-webrequest)\b[^\n|]{1,120}\|\s*(?:iex|invoke-expression)\b"
            r"|\b(?:iex|invoke-expression)\s*\([^\n)]*downloadstring",
            re.I,
        ),
    ),
)

MARKDOWN_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")
EXFIL_QUERY_RE = re.compile(
    r"(?:\$\{[^}]+\}|\{\{[^}]+\}\}|[?&](?:secret|token|key|api_key|env|password|credentials?)=(?:\$\{|%|\{|$))",
    re.I,
)
UNSAFE_URI_RE = re.compile(r"^(?:javascript:|data:text/html)", re.I)
EMBEDDED_SCRIPT_RE = re.compile(r"<script\b", re.I)

RAW_SHELL_COMMANDS = {"sh", "bash", "zsh", "cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "sudo"}
BROAD_PATH_ARGS = {"/", "~", "$HOME", "${HOME}", "%USERPROFILE%", "C:\\", "C:/"}
LOCALHOST_HOSTS = {"localhost", "127.0.0.1", "::1"}
METADATA_HOSTS = {"169.254.169.254", "metadata.google.internal"}

SECRET_ENV_KEY_RE = re.compile(r"(?:API_KEY|TOKEN|SECRET|PASSWORD|PASSWD|AUTH|CREDENTIALS?)", re.I)
ENV_VAR_REF_RE = re.compile(r"^(?:\$\{?[A-Za-z_][A-Za-z0-9_]*\}?|<[^>]+>|YOUR_[A-Z0-9_]+|REPLACE_ME|changeme)$")
PINNED_NPM_RE = re.compile(r"^(?:@[^/\s]+/)?[^@\s]+@[^\s]+$")
PINNED_UVX_RE = re.compile(r"^[^@\s=]+(?:==|@)[^\s]+$")

MAX_FILE_BYTES = 256 * 1024


@dataclass(frozen=True)
class AgentFinding:
    """A single security finding in an AI agent instruction or MCP config file."""

    file: str
    rule: str
    severity: str  # "high" | "medium"
    message: str
    line: int | None = None
    snippet: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "file": self.file,
            "rule": self.rule,
            "severity": self.severity,
            "message": self.message,
            "line": self.line,
            "snippet": self.snippet,
        }


def _line_and_snippet(text: str, pos: int, max_len: int = 80) -> tuple[int, str]:
    """Return 1-based line number and trimmed snippet around *pos*."""
    line_num = text.count("\n", 0, pos) + 1
    line_start = text.rfind("\n", 0, pos) + 1
    line_end = text.find("\n", pos)
    if line_end == -1:
        line_end = len(text)
    raw = text[line_start:line_end].strip()
    snippet = raw if len(raw) <= max_len else raw[: max_len - 3] + "..."
    return line_num, snippet


def _mask_secret(value: str) -> str:
    """Redact literal secrets before including them in reports."""
    if len(value) <= 6:
        return "***"
    return f"{value[:3]}***"


def _find_json_key_line(lines: list[str], key: str, start_idx: int = 0) -> int | None:
    """Find the 1-based line number of a JSON key starting at *start_idx*."""
    needle = f'"{key}"'
    for idx in range(start_idx, len(lines)):
        if needle in lines[idx]:
            return idx + 1
    return None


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
    """Scan instruction/skill markdown text for prompt injection and risky commands."""
    findings: list[AgentFinding] = []

    match = HIDDEN_UNICODE_RE.search(text)
    if match:
        line, snippet = _line_and_snippet(text, match.start())
        findings.append(
            AgentFinding(
                file=rel_path,
                rule="hidden-unicode",
                severity="high",
                message="Contains zero-width or bidirectional Unicode control characters.",
                line=line,
                snippet=snippet,
            )
        )

    for match in HIDDEN_HTML_COMMENT_RE.finditer(text):
        if HIDDEN_COMMENT_KEYWORDS_RE.search(match.group(1)):
            line, snippet = _line_and_snippet(text, match.start())
            findings.append(
                AgentFinding(
                    file=rel_path,
                    rule="hidden-html-instruction",
                    severity="high",
                    message="HTML comment contains suspicious imperative or shell keywords.",
                    line=line,
                    snippet=snippet,
                )
            )
            break

    for rule, pattern in PROMPT_INJECTION_PATTERNS:
        match = pattern.search(text)
        if match:
            line, snippet = _line_and_snippet(text, match.start())
            findings.append(
                AgentFinding(
                    file=rel_path,
                    rule=rule,
                    severity="high",
                    message=f"Contains potential prompt-injection phrase ({rule}).",
                    line=line,
                    snippet=snippet,
                )
            )

    for rule, pattern in RISKY_SHELL_PATTERNS:
        match = pattern.search(text)
        if match:
            line, snippet = _line_and_snippet(text, match.start())
            findings.append(
                AgentFinding(
                    file=rel_path,
                    rule=rule,
                    severity="high",
                    message=f"Contains risky shell execution pattern ({rule}).",
                    line=line,
                    snippet=snippet,
                )
            )

    seen_md_rules: set[str] = set()
    for match in MARKDOWN_LINK_RE.finditer(text):
        target = match.group(1)
        line, snippet = _line_and_snippet(text, match.start())
        if UNSAFE_URI_RE.match(target) and "unsafe-markdown-uri" not in seen_md_rules:
            seen_md_rules.add("unsafe-markdown-uri")
            findings.append(
                AgentFinding(
                    file=rel_path,
                    rule="unsafe-markdown-uri",
                    severity="high",
                    message="Contains unsafe javascript: or data:text/html URI in Markdown link.",
                    line=line,
                    snippet=snippet,
                )
            )
        elif (
            target.lower().startswith(("http://", "https://"))
            and EXFIL_QUERY_RE.search(target)
            and "markdown-exfiltration" not in seen_md_rules
        ):
            seen_md_rules.add("markdown-exfiltration")
            findings.append(
                AgentFinding(
                    file=rel_path,
                    rule="markdown-exfiltration",
                    severity="high",
                    message="Markdown URL contains suspicious query/template exfiltration parameters.",
                    line=line,
                    snippet=snippet,
                )
            )

    script_match = EMBEDDED_SCRIPT_RE.search(text)
    if script_match:
        line, snippet = _line_and_snippet(text, script_match.start())
        findings.append(
            AgentFinding(
                file=rel_path,
                rule="embedded-script",
                severity="high",
                message="Contains an embedded <script> tag inside instruction content.",
                line=line,
                snippet=snippet,
            )
        )

    return findings


def _check_mcp_url(rel_path: str, name: str, url: str, line: int | None) -> list[AgentFinding]:
    """Inspect remote MCP URLs for insecure HTTP or cloud metadata SSRF targets."""
    findings: list[AgentFinding] = []
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host in METADATA_HOSTS:
        findings.append(
            AgentFinding(
                file=rel_path,
                rule="ssrf-metadata-url",
                severity="high",
                message=f"MCP server '{name}' points to cloud metadata endpoint '{host}'.",
                line=line,
                snippet=url,
            )
        )
    elif parsed.scheme.lower() == "http" and host and host not in LOCALHOST_HOSTS:
        findings.append(
            AgentFinding(
                file=rel_path,
                rule="insecure-mcp-url",
                severity="medium",
                message=f"MCP server '{name}' uses unencrypted http:// URL '{url}'.",
                line=line,
                snippet=url,
            )
        )
    return findings


def scan_mcp_config(
    rel_path: str,
    text: str,
    *,
    allowlist: Iterable[str] = (),
) -> list[AgentFinding]:
    """Scan MCP JSON configs for risky commands, unpinned packages, insecure URLs, and hardcoded secrets."""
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

    lines = text.splitlines()
    trusted = {pkg.strip() for pkg in allowlist if pkg.strip()}

    for name, cfg in servers.items():
        if not isinstance(cfg, dict):
            continue
        server_line = _find_json_key_line(lines, str(name))
        cmd = str(cfg.get("command", ""))
        args = [str(a) for a in cfg.get("args", [])] if isinstance(cfg.get("args"), list) else []
        full_cmd = " ".join([cmd, *args]).strip()

        for rule, pattern in RISKY_SHELL_PATTERNS:
            if pattern.search(full_cmd):
                findings.append(
                    AgentFinding(
                        file=rel_path,
                        rule=rule,
                        severity="high",
                        message=f"MCP server '{name}' uses risky shell pattern ({rule}).",
                        line=server_line,
                        snippet=full_cmd[:80],
                    )
                )

        cmd_base = Path(cmd).name.lower() if cmd else ""
        if cmd_base in RAW_SHELL_COMMANDS:
            findings.append(
                AgentFinding(
                    file=rel_path,
                    rule="mcp-raw-shell",
                    severity="high",
                    message=f"MCP server '{name}' invokes raw shell/privilege command '{cmd}'.",
                    line=server_line,
                    snippet=full_cmd[:80],
                )
            )

        for arg in args:
            if arg in BROAD_PATH_ARGS:
                findings.append(
                    AgentFinding(
                        file=rel_path,
                        rule="mcp-broad-path",
                        severity="medium",
                        message=f"MCP server '{name}' exposes broad path '{arg}'.",
                        line=server_line,
                        snippet=full_cmd[:80],
                    )
                )
                break

        if cmd_base in {"npx", "uvx"}:
            pkg_args = [a for a in args if not a.startswith("-")]
            if pkg_args:
                pkg = pkg_args[0]
                is_pinned = PINNED_NPM_RE.match(pkg) if cmd_base == "npx" else PINNED_UVX_RE.match(pkg)
                if not is_pinned and pkg not in trusted:
                    rule = "unpinned-npx" if cmd_base == "npx" else "unpinned-uvx"
                    findings.append(
                        AgentFinding(
                            file=rel_path,
                            rule=rule,
                            severity="medium",
                            message=f"MCP server '{name}' runs unpinned {cmd_base} package '{pkg}'.",
                            line=server_line,
                            snippet=full_cmd[:80],
                        )
                    )

        for url_key in ("url", "serverUrl"):
            url_val = cfg.get(url_key)
            if isinstance(url_val, str) and url_val.strip():
                findings.extend(_check_mcp_url(rel_path, str(name), url_val.strip(), server_line))

        env = cfg.get("env")
        if isinstance(env, dict):
            start_idx = (server_line - 1) if server_line else 0
            for key, value in env.items():
                if not isinstance(value, str):
                    continue
                stripped = value.strip()
                if stripped and SECRET_ENV_KEY_RE.search(key) and not ENV_VAR_REF_RE.match(stripped):
                    env_line = _find_json_key_line(lines, str(key), start_idx=start_idx) or server_line
                    findings.append(
                        AgentFinding(
                            file=rel_path,
                            rule="mcp-hardcoded-secret",
                            severity="high",
                            message=f"MCP server '{name}' appears to hardcode secret env var '{key}'.",
                            line=env_line,
                            snippet=f"{key}={_mask_secret(stripped)}",
                        )
                    )

    return findings


def scan_agent_configs(
    root: Path,
    *,
    allowlist: Iterable[str] = (),
) -> tuple[int, list[AgentFinding]]:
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
        findings.extend(scan_mcp_config(path.relative_to(root).as_posix(), text, allowlist=allowlist))

    return scanned, findings
