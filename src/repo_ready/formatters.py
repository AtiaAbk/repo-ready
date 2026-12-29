"""Output formatters for repo-ready (text, markdown, json, html, sarif, svg badge)."""

from __future__ import annotations

import html
import json
from collections.abc import Sequence

from . import __version__
from .agent_security import AgentFinding
from .checks import AuditReport, CheckResult


def render_text(report: AuditReport) -> str:
    """Render a full audit report as plain text."""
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
    """Render a full audit report as a GitHub-flavored Markdown table."""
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


def render_agent_text(target_label: str, scanned: int, findings: Sequence[AgentFinding]) -> str:
    """Render an --agent-only scan report as plain text."""
    lines = [
        f"repo-ready AI agent & MCP scan: {target_label}",
        f"Files scanned: {scanned} | Findings: {len(findings)}",
    ]
    for f in findings:
        loc = f"{f.file}:{f.line}" if f.line else f.file
        lines.append(f"[{f.severity.upper()}] {loc} ({f.rule}): {f.message}")
        if f.snippet:
            lines.append(f"       snippet: {f.snippet}")
    return "\n".join(lines)


def render_agent_markdown(target_label: str, scanned: int, findings: Sequence[AgentFinding]) -> str:
    """Render an --agent-only scan report as Markdown."""
    status = "✅ Clean" if not findings else f"⚠️ {len(findings)} finding(s)"
    lines = [
        f"## repo-ready AI Agent & MCP Scan — **{status}**",
        "",
        f"- **Target:** `{target_label}`",
        f"- **Files scanned:** {scanned}",
        "",
    ]
    if findings:
        lines.extend(
            [
                "| Severity | Location | Rule | Details |",
                "| :---: | :--- | :--- | :--- |",
            ]
        )
        for f in findings:
            loc = f"{f.file}:{f.line}" if f.line else f.file
            lines.append(f"| {f.severity.upper()} | `{loc}` | `{f.rule}` | {f.message} |")
    return "\n".join(lines)


def _grade_color(grade: str) -> str:
    if grade in {"A+", "A"}:
        return "#2ea44f"
    if grade == "B":
        return "#0969da"
    if grade == "C":
        return "#bf8700"
    return "#cf222e"


def render_badge(report: AuditReport) -> str:
    """Render an SVG status badge for the audit score and grade."""
    label = "repo-ready"
    value = f"{report.score}/{report.max_score} ({report.grade})"
    left_w = len(label) * 7 + 16
    right_w = len(value) * 7 + 16
    total_w = left_w + right_w
    color = _grade_color(report.grade)
    esc_val = html.escape(value)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="20" role="img" '
        f'aria-label="{label}: {esc_val}">'
        f'<rect width="{left_w}" height="20" fill="#555"/>'
        f'<rect x="{left_w}" width="{right_w}" height="20" fill="{color}"/>'
        f'<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,sans-serif" font-size="11">'
        f'<text x="{left_w / 2:.1f}" y="14">{label}</text>'
        f'<text x="{left_w + right_w / 2:.1f}" y="14">{esc_val}</text>'
        f"</g></svg>"
    )


def _html_shell(title: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  :root {{ color-scheme: light dark; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }}
  body {{ max-width: 960px; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; }}
  .card {{ border: 1px solid #d0d7de; border-radius: 10px; padding: 1.25rem; margin-bottom: 1.5rem; }}
  .score {{ font-size: 2rem; font-weight: 700; margin: 0.25rem 0; }}
  .badge {{ display: inline-block; padding: 0.2rem 0.6rem; border-radius: 999px; color: #fff; font-weight: 600; font-size: 0.85rem; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 1rem; }}
  th, td {{ text-align: left; padding: 0.6rem 0.75rem; border-bottom: 1px solid #d0d7de; vertical-align: top; }}
  .pass {{ color: #1a7f37; font-weight: 600; }}
  .fail {{ color: #cf222e; font-weight: 600; }}
  .sev-high {{ background: #cf222e; }}
  .sev-medium {{ background: #bf8700; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 0.9em; }}
  .hint {{ display: block; opacity: 0.8; font-size: 0.9em; margin-top: 0.2rem; }}
</style>
</head>
<body>
{body_html}
</body>
</html>"""


def _render_findings_table(findings: Sequence[dict[str, object]]) -> str:
    if not findings:
        return ""
    rows = []
    for f in findings:
        sev = str(f.get("severity", "medium")).lower()
        sev_cls = "sev-high" if sev == "high" else "sev-medium"
        file_name = html.escape(str(f.get("file", "")))
        line = f.get("line")
        loc = f"{file_name}:{line}" if line else file_name
        rule = html.escape(str(f.get("rule", "")))
        msg = html.escape(str(f.get("message", "")))
        snippet = str(f.get("snippet", "")).strip()
        snippet_html = f'<span class="hint"><code>{html.escape(snippet)}</code></span>' if snippet else ""
        rows.append(
            f'<tr><td><span class="badge {sev_cls}">{html.escape(sev.upper())}</span></td>'
            f"<td><code>{loc}</code></td><td><code>{rule}</code></td><td>{msg}{snippet_html}</td></tr>"
        )
    return (
        "<div class=\"card\"><h2>Security Findings</h2>"
        "<table><thead><tr><th>Severity</th><th>Location</th><th>Rule</th><th>Details</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def render_html(report: AuditReport) -> str:
    """Render a self-contained HTML report for a full audit."""
    color = _grade_color(report.grade)
    rows = []
    all_findings: list[dict[str, object]] = []
    for r in report.results:
        all_findings.extend(r.findings)
        status_cls = "pass" if r.passed else "fail"
        status_txt = "PASS" if r.passed else "FAIL"
        hint_html = f'<span class="hint">{html.escape(r.hint)}</span>' if (not r.passed and r.hint) else ""
        rows.append(
            f'<tr><td class="{status_cls}">{status_txt}</td>'
            f"<td>{html.escape(r.title)}</td>"
            f"<td>{r.points}/{r.max_points}</td>"
            f"<td>{html.escape(r.message)}{hint_html}</td></tr>"
        )
    header = (
        '<div class="card">'
        f"<h1>repo-ready Audit Report</h1>"
        f"<p><strong>Target:</strong> <code>{html.escape(report.path)}</code></p>"
        f'<div class="score">{report.score}/{report.max_score} '
        f'<span class="badge" style="background:{color}">Grade {html.escape(report.grade)}</span></div>'
        "</div>"
    )
    table = (
        '<div class="card"><h2>Checks</h2>'
        "<table><thead><tr><th>Status</th><th>Check</th><th>Score</th><th>Details</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )
    return _html_shell(f"repo-ready: {report.path}", header + table + _render_findings_table(all_findings))


def render_agent_html(target_label: str, scanned: int, findings: Sequence[AgentFinding]) -> str:
    """Render a self-contained HTML report for an --agent-only scan."""
    color = "#2ea44f" if not findings else "#cf222e"
    summary = "Clean — no risks found" if not findings else f"{len(findings)} finding(s) detected"
    header = (
        '<div class="card">'
        "<h1>repo-ready AI Agent &amp; MCP Scan</h1>"
        f"<p><strong>Target:</strong> <code>{html.escape(target_label)}</code></p>"
        f"<p><strong>Files scanned:</strong> {scanned}</p>"
        f'<div class="score"><span class="badge" style="background:{color}">{html.escape(summary)}</span></div>'
        "</div>"
    )
    findings_html = _render_findings_table([f.to_dict() for f in findings])
    return _html_shell(f"repo-ready agent scan: {target_label}", header + findings_html)


def _sarif_envelope(rules: list[dict[str, object]], results: list[dict[str, object]]) -> str:
    payload = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "repo-ready",
                        "version": __version__,
                        "informationUri": "https://github.com/AtiaAbk/repo-ready",
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(payload, indent=2)


def _finding_to_sarif_result(rule_id: str, level: str, message: str, file_path: str, line: int | None) -> dict[str, object]:
    phys: dict[str, object] = {"artifactLocation": {"uri": file_path}}
    if line and line >= 1:
        phys["region"] = {"startLine": int(line)}
    return {
        "ruleId": rule_id,
        "level": level,
        "message": {"text": message},
        "locations": [{"physicalLocation": phys}],
    }


def render_sarif(report: AuditReport) -> str:
    """Render a full audit report as SARIF v2.1.0."""
    rules: dict[str, dict[str, object]] = {}
    sarif_results: list[dict[str, object]] = []

    for r in report.results:
        if r.passed:
            continue
        if r.findings:
            for f in r.findings:
                rule_id = str(f.get("rule", r.id))
                sev = str(f.get("severity", "medium")).lower()
                level = "error" if sev == "high" else "warning"
                rules.setdefault(rule_id, {"id": rule_id, "shortDescription": {"text": r.title}})
                line_val = f.get("line")
                line_int = int(line_val) if isinstance(line_val, int) else None
                sarif_results.append(
                    _finding_to_sarif_result(
                        rule_id=rule_id,
                        level=level,
                        message=str(f.get("message", r.message)),
                        file_path=str(f.get("file", ".")),
                        line=line_int,
                    )
                )
        else:
            rules.setdefault(r.id, {"id": r.id, "shortDescription": {"text": r.title}})
            level = "error" if r.category in {"security", "ai-security"} else "warning"
            sarif_results.append(
                _finding_to_sarif_result(
                    rule_id=r.id,
                    level=level,
                    message=f"{r.message} {r.hint}".strip(),
                    file_path=".",
                    line=None,
                )
            )
    return _sarif_envelope(list(rules.values()), sarif_results)


def render_agent_sarif(findings: Sequence[AgentFinding]) -> str:
    """Render --agent-only findings as SARIF v2.1.0."""
    rules: dict[str, dict[str, object]] = {}
    sarif_results: list[dict[str, object]] = []
    for f in findings:
        rules.setdefault(f.rule, {"id": f.rule, "shortDescription": {"text": f.rule}})
        level = "error" if f.severity == "high" else "warning"
        sarif_results.append(
            _finding_to_sarif_result(
                rule_id=f.rule,
                level=level,
                message=f.message,
                file_path=f.file,
                line=f.line,
            )
        )
    return _sarif_envelope(list(rules.values()), sarif_results)
