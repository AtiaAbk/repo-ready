"""Command-line interface for repo-ready."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from . import __version__
from .agent_security import scan_agent_configs
from .checks import AuditReport, audit


def render_text(report: AuditReport) -> str:
    lines = [
        f"repo-ready audit: {report.path}",
        f"Score: {report.score}/{report.max_score}  (Grade: {report.grade})",
        "-" * 60,
    ]
    for r in report.results:
        badge = "PASS" if r.passed else "FAIL"
        lines.append(f"[{badge}] {r.title:<28} {r.points:>2}/{r.max_points:<2}  {r.message}")
        if not r.passed and r.hint:
            lines.append(f"       -> {r.hint}")
    return "\n".join(lines)


def render_markdown(report: AuditReport) -> str:
    lines = [
        f"## repo-ready audit — **{report.score}/{report.max_score} ({report.grade})**",
        "",
        "| Status | Check | Score | Details |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for r in report.results:
        status = "✅" if r.passed else "❌"
        detail = r.message if r.passed else f"{r.message} _{r.hint}_"
        lines.append(f"| {status} | {r.title} | {r.points}/{r.max_points} | {detail} |")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repo-ready",
        description="Audit open-source repository readiness, community health, and basic security hygiene.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Path to the repository to audit (default: current directory).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "markdown"),
        default="text",
        help="Output format (default: text).",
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
        "--agent-only",
        action="store_true",
        help="Only scan AI agent instruction files and MCP configs (AGENTS.md, CLAUDE.md, SKILL.md, mcp.json).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.fail_under is not None and not (0 <= args.fail_under <= 100):
        parser.error("--fail-under must be between 0 and 100")

    if args.agent_only:
        from pathlib import Path

        root = Path(args.path).resolve()
        if not root.is_dir():
            print(f"repo-ready: Not a directory: {root}", file=sys.stderr)
            return 2
        scanned, findings = scan_agent_configs(root)
        if args.format == "json":
            print(
                json.dumps(
                    {
                        "path": str(root),
                        "files_scanned": scanned,
                        "findings": [f.to_dict() for f in findings],
                    },
                    indent=2,
                )
            )
        else:
            print(f"repo-ready AI agent & MCP scan: {root}")
            print(f"Files scanned: {scanned} | Findings: {len(findings)}")
            for f in findings:
                print(f"[{f.severity.upper()}] {f.file} ({f.rule}): {f.message}")
        return 1 if findings else 0

    ignored = {item.strip() for raw in args.ignore for item in raw.split(",") if item.strip()}

    try:
        report = audit(args.path, ignore=ignored)
    except (FileNotFoundError, ValueError) as exc:
        print(f"repo-ready: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    elif args.format == "markdown":
        print(render_markdown(report))
    else:
        print(render_text(report))

    if args.fail_under is not None and report.score < args.fail_under:
        return 1
    return 0
