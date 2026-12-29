"""Command-line interface for repo-ready."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Callable, Sequence

from . import __version__
from .agent_security import scan_agent_configs
from .checks import CHECK_BY_ID, CHECK_DESCRIPTIONS, AuditReport, audit
from .config import ProjectConfig, load_config
from .formatters import (
    render_agent_html,
    render_agent_markdown,
    render_agent_sarif,
    render_agent_text,
    render_badge,
    render_html,
    render_markdown,
    render_sarif,
    render_text,
)
from .remote import parse_github_url, resolved_target
from .scaffolder import scaffold_missing
from .webui import DEFAULT_PORT, serve_ui

__all__ = ["build_parser", "main", "render_markdown", "render_text"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repo-ready",
        description="Audit open-source repository readiness, community health, and AI agent/MCP security.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Local folder path or GitHub URL (https://github.com/owner/repo) to audit (default: current directory).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "markdown", "html", "sarif", "badge"),
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--out",
        default=None,
        metavar="FILE",
        help="Write rendered output to FILE instead of stdout.",
    )
    parser.add_argument(
        "--fail-under",
        type=int,
        default=None,
        metavar="SCORE",
        help="Exit with code 1 if the score is below SCORE (0-100).",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="CHECK_ID",
        help="Skip a check ID (repeatable or comma-separated).",
    )
    parser.add_argument(
        "--config",
        default=None,
        metavar="FILE",
        help="Path to a .repo-ready.json configuration file.",
    )
    parser.add_argument(
        "--no-config",
        action="store_true",
        help="Ignore any .repo-ready.json file in the target repository.",
    )
    parser.add_argument(
        "--agent-only",
        action="store_true",
        help="Only scan AI agent instruction files and MCP configs (AGENTS.md, CLAUDE.md, SKILL.md, mcp.json).",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Create missing starter open-source files (LICENSE, .gitignore, SECURITY.md, etc.) before auditing.",
    )
    parser.add_argument(
        "--author",
        default="Project Maintainers",
        help="Copyright holder name used if --fix generates LICENSE.",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Prompt for folder/URL and audit mode interactively.",
    )
    parser.add_argument(
        "--ui",
        action="store_true",
        help="Launch the visual localhost web dashboard in your browser.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Port for the --ui localhost server (default: {DEFAULT_PORT}).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open a browser automatically when starting --ui.",
    )
    parser.add_argument(
        "--list-checks",
        action="store_true",
        help="List available check IDs and exit.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _strip_drag_drop_path(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("& "):
        cleaned = cleaned[2:].strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1]
    return cleaned


def _prompt_interactive(
    args: argparse.Namespace,
    input_fn: Callable[[str], str] | None = None,
) -> None:
    prompt = input if input_fn is None else input_fn
    print("repo-ready interactive setup (drag & drop a folder or paste a GitHub URL)")
    raw_target = _strip_drag_drop_path(prompt("Folder path or GitHub URL [.]: "))
    if raw_target:
        args.path = raw_target
    print("Choose check mode:")
    print("  1) AI agent & MCP safety scan only (--agent-only)")
    print("  2) Full repository audit (default)")
    print("  3) Full audit + save HTML report (repo-ready-report.html)")
    choice = prompt("Selection [2]: ").strip()
    if choice == "1":
        args.agent_only = True
    elif choice == "3":
        args.format = "html"
        args.out = args.out or "repo-ready-report.html"


def _emit_output(rendered: str, out_path: str | None) -> None:
    if out_path is not None:
        dest = Path(out_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(rendered + "\n", encoding="utf-8")
        print(f"repo-ready: wrote report to {dest}")
    else:
        print(rendered)


def _render_agent_output(fmt: str, label: str, scanned: int, findings: list) -> str:
    if fmt == "json":
        return json.dumps(
            {
                "path": label,
                "files_scanned": scanned,
                "findings": [f.to_dict() for f in findings],
            },
            indent=2,
        )
    if fmt == "markdown":
        return render_agent_markdown(label, scanned, findings)
    if fmt == "html":
        return render_agent_html(label, scanned, findings)
    if fmt == "sarif":
        return render_agent_sarif(findings)
    return render_agent_text(label, scanned, findings)


def _render_audit_output(fmt: str, report: AuditReport) -> str:
    if fmt == "json":
        return json.dumps(report.to_dict(), indent=2)
    if fmt == "markdown":
        return render_markdown(report)
    if fmt == "html":
        return render_html(report)
    if fmt == "sarif":
        return render_sarif(report)
    if fmt == "badge":
        return render_badge(report)
    return render_text(report)


def _list_checks() -> int:
    print("Available repo-ready checks:")
    for check_id, fn in CHECK_BY_ID.items():
        desc = CHECK_DESCRIPTIONS.get(check_id, "")
        print(f"  {check_id:<18} {desc}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_checks:
        return _list_checks()

    if args.ui:
        if not (0 <= args.port <= 65535):
            parser.error("--port must be between 0 and 65535")
        is_remote_ui = parse_github_url(args.path) is not None
        default_target = args.path if is_remote_ui else str(Path(args.path).resolve())
        auto_scan = is_remote_ui or Path(default_target).is_dir()
        return serve_ui(
            port=args.port,
            default_target=default_target,
            auto_scan=auto_scan,
            open_browser=not args.no_browser,
        )

    if args.interactive:
        try:
            _prompt_interactive(args)
        except (EOFError, KeyboardInterrupt):
            print("\nrepo-ready: cancelled.", file=sys.stderr)
            return 2

    if args.fail_under is not None and not (0 <= args.fail_under <= 100):
        parser.error("--fail-under must be between 0 and 100")

    is_remote = parse_github_url(args.path) is not None
    if args.fix and is_remote:
        print("repo-ready: --fix can only be used on a local directory.", file=sys.stderr)
        return 2
    if args.agent_only and args.format == "badge":
        print("repo-ready: --format badge is not supported with --agent-only.", file=sys.stderr)
        return 2

    try:
        with resolved_target(args.path) as (root, display_label):
            if not root.is_dir():
                print(f"repo-ready: Not a directory: {root}", file=sys.stderr)
                return 2

            cfg = (
                ProjectConfig()
                if args.no_config
                else load_config(root, Path(args.config) if args.config else None)
            )

            if args.agent_only:
                scanned, findings = scan_agent_configs(root, allowlist=cfg.trusted_mcp_packages)
                rendered = _render_agent_output(args.format, display_label, scanned, findings)
                _emit_output(rendered, args.out)
                return 1 if findings else 0

            if args.fix:
                created = scaffold_missing(root, author=args.author)
                if created:
                    print(f"repo-ready: created {len(created)} starter file(s): {', '.join(created)}")
                else:
                    print("repo-ready: no missing starter files to create.")

            cli_ignored = {item.strip() for raw in args.ignore for item in raw.split(",") if item.strip()}
            ignored = set(cfg.ignore) | cli_ignored
            report = audit(
                root,
                ignore=ignored,
                trusted_mcp_packages=cfg.trusted_mcp_packages,
                extra_secret_patterns=cfg.extra_secret_patterns,
            )
            if is_remote:
                report = AuditReport(path=display_label, results=report.results)

            rendered = _render_audit_output(args.format, report)
            _emit_output(rendered, args.out)

            fail_under = args.fail_under if args.fail_under is not None else cfg.fail_under
            if fail_under is not None and report.score < fail_under:
                return 1
            return 0
    except (FileNotFoundError, ValueError) as exc:
        print(f"repo-ready: {exc}", file=sys.stderr)
        return 2
