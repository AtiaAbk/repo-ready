"""Localhost web server and JSON API for the repo-ready desktop-like UI."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from . import __version__
from .agent_security import scan_agent_configs
from .checks import AuditReport, audit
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
from .ui_assets import render_app_html

DEFAULT_PORT = 8765
MAX_REQUEST_BYTES = 1024 * 1024  # 1 MiB

EXPORT_CONTENT_TYPES = {
    "html": "text/html; charset=utf-8",
    "markdown": "text/markdown; charset=utf-8",
    "json": "application/json; charset=utf-8",
    "sarif": "application/sarif+json; charset=utf-8",
    "badge": "image/svg+xml; charset=utf-8",
    "text": "text/plain; charset=utf-8",
}


FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    '<rect width="24" height="24" rx="6" fill="#4f46e5"/>'
    '<path d="M12 19s5-2.5 5-6.5V7l-5-2-5 2v5.5C7 16.5 12 19 12 19z" fill="none" stroke="#fff" stroke-width="1.8"/>'
    '<path d="m9.8 11.8 1.6 1.6 3-3" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round"/>'
    "</svg>"
)


def _strip_quotes(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("& "):
        cleaned = cleaned[2:].strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1]
    return cleaned


def _build_audit_verdict(report: AuditReport, fail_under: int | None) -> dict[str, str]:
    sec_risk_failed = any(not r.passed and r.id in {"secrets", "agent_security"} for r in report.results)
    if sec_risk_failed:
        return {
            "level": "danger",
            "title": "Security Risks Found — Review Before Running",
            "summary": "Potential secrets, active Git hooks, or unsafe AI/MCP instructions were detected. Inspect the Security Findings section below before executing anything in this folder.",
        }
    pct = round(report.percentage) if report.max_score else 0
    if fail_under is not None and pct < fail_under:
        return {
            "level": "warning",
            "title": f"Score {pct}% ({report.score}/{report.max_score}) Is Below Your {fail_under}% Goal",
            "summary": "No leaked secrets or AI/MCP risks were detected, though documentation or project setup items are missing below your target score.",
        }
    if report.failed > 0:
        return {
            "level": "warning",
            "title": "Safe to Open — Some Project Files Missing",
            "summary": "No leaked secrets or AI/MCP traps were detected. A few optional documentation or setup items can be improved.",
        }
    return {
        "level": "safe",
        "title": "Safe & Ready to Use",
        "summary": "No hidden commands, leaked secrets, or unsafe AI instructions were found, and all project checks passed.",
    }


def _build_agent_verdict(scanned: int, findings: list[Any]) -> dict[str, str]:
    if findings:
        return {
            "level": "danger",
            "title": f"{len(findings)} AI / MCP Risk(s) Detected",
            "summary": "Do not open this folder in an AI assistant or run its MCP tools until you review the flagged lines below.",
        }
    if scanned == 0:
        return {
            "level": "safe",
            "title": "No AI / MCP Config Files Found",
            "summary": "No AGENTS.md, CLAUDE.md, SKILL.md, cursor rules, or MCP config files were present in this target.",
        }
    return {
        "level": "safe",
        "title": "AI & MCP Files Look Safe",
        "summary": f"Scanned {scanned} AI instruction/MCP config file(s) with zero security findings.",
    }


def _pick_folder_dialog(initial_dir: str = ".") -> str:
    """Open a native folder picker dialog in a clean subprocess so Tk stays thread-safe."""
    script = (
        "import pathlib, sys, tkinter as tk; from tkinter import filedialog; "
        "root = tk.Tk(); root.withdraw(); root.attributes('-topmost', True); "
        "init = pathlib.Path(sys.argv[1]).expanduser(); "
        "start = str(init) if init.is_dir() else str(pathlib.Path.home()); "
        "chosen = filedialog.askdirectory(initialdir=start, title='Select a folder to scan with repo-ready'); "
        "root.destroy(); print(chosen or '')"
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-c", script, initial_dir],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"Could not launch folder picker: {exc}") from exc
    if proc.returncode != 0:
        err = proc.stderr.strip() or "Folder picker is unavailable in this Python environment."
        raise RuntimeError(err)
    return proc.stdout.strip()


def _execute_scan(payload: dict[str, Any]) -> dict[str, Any]:
    raw_target = _strip_quotes(str(payload.get("target") or ".")) or "."
    agent_only = bool(payload.get("agent_only", False))
    no_config = bool(payload.get("no_config", False))
    ignore_raw = payload.get("ignore") or []
    if not isinstance(ignore_raw, list) or not all(isinstance(x, str) for x in ignore_raw):
        raise ValueError("'ignore' must be a list of check IDs.")

    fail_under = payload.get("fail_under")
    if fail_under is not None:
        if isinstance(fail_under, bool) or not isinstance(fail_under, int) or not (0 <= fail_under <= 100):
            raise ValueError("'fail_under' must be an integer between 0 and 100.")

    is_remote = parse_github_url(raw_target) is not None
    started = time.perf_counter()

    with resolved_target(raw_target) as (root, display_label):
        if not root.is_dir():
            raise FileNotFoundError(f"Not a directory: {root}")
        cfg = ProjectConfig() if no_config else load_config(root)

        if agent_only:
            scanned, findings = scan_agent_configs(root, allowlist=cfg.trusted_mcp_packages)
            elapsed_ms = round((time.perf_counter() - started) * 1000)
            return {
                "mode": "agent_only",
                "target": display_label,
                "is_remote": is_remote,
                "duration_ms": elapsed_ms,
                "files_scanned": scanned,
                "findings": [f.to_dict() for f in findings],
                "verdict": _build_agent_verdict(scanned, findings),
            }

        ignored = set(cfg.ignore) | {item.strip() for item in ignore_raw if item.strip()}
        report = audit(
            root,
            ignore=ignored,
            trusted_mcp_packages=cfg.trusted_mcp_packages,
            extra_secret_patterns=cfg.extra_secret_patterns,
        )
        if is_remote:
            report = AuditReport(path=display_label, results=report.results)

        effective_fail = fail_under if fail_under is not None else cfg.fail_under
        pct = round(report.percentage) if report.max_score else 0
        elapsed_ms = round((time.perf_counter() - started) * 1000)
        return {
            "mode": "audit",
            "target": display_label,
            "is_remote": is_remote,
            "duration_ms": elapsed_ms,
            "fail_under": effective_fail,
            "passed_threshold": effective_fail is None or pct >= effective_fail,
            "report": report.to_dict(),
            "verdict": _build_audit_verdict(report, effective_fail),
        }


def _execute_export(payload: dict[str, Any]) -> tuple[str, str]:
    fmt = str(payload.get("format") or "html").lower()
    if fmt not in EXPORT_CONTENT_TYPES:
        raise ValueError(f"Unsupported export format: {fmt}")

    raw_target = _strip_quotes(str(payload.get("target") or ".")) or "."
    agent_only = bool(payload.get("agent_only", False))
    no_config = bool(payload.get("no_config", False))
    ignore_raw = payload.get("ignore") or []
    is_remote = parse_github_url(raw_target) is not None

    with resolved_target(raw_target) as (root, display_label):
        if not root.is_dir():
            raise FileNotFoundError(f"Not a directory: {root}")
        cfg = ProjectConfig() if no_config else load_config(root)

        if agent_only:
            if fmt == "badge":
                raise ValueError("SVG badge export is only available in Full Audit mode.")
            scanned, findings = scan_agent_configs(root, allowlist=cfg.trusted_mcp_packages)
            if fmt == "json":
                content = json.dumps(
                    {"path": display_label, "files_scanned": scanned, "findings": [f.to_dict() for f in findings]},
                    indent=2,
                )
            elif fmt == "markdown":
                content = render_agent_markdown(display_label, scanned, findings)
            elif fmt == "html":
                content = render_agent_html(display_label, scanned, findings)
            elif fmt == "sarif":
                content = render_agent_sarif(findings)
            else:
                content = render_agent_text(display_label, scanned, findings)
            return content, EXPORT_CONTENT_TYPES[fmt]

        ignored = set(cfg.ignore) | {str(item).strip() for item in ignore_raw if str(item).strip()}
        report = audit(
            root,
            ignore=ignored,
            trusted_mcp_packages=cfg.trusted_mcp_packages,
            extra_secret_patterns=cfg.extra_secret_patterns,
        )
        if is_remote:
            report = AuditReport(path=display_label, results=report.results)

        if fmt == "json":
            content = json.dumps(report.to_dict(), indent=2)
        elif fmt == "markdown":
            content = render_markdown(report)
        elif fmt == "html":
            content = render_html(report)
        elif fmt == "sarif":
            content = render_sarif(report)
        elif fmt == "badge":
            content = render_badge(report)
        else:
            content = render_text(report)
        return content, EXPORT_CONTENT_TYPES[fmt]


class _RepoReadyHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        handler_cls: type[BaseHTTPRequestHandler],
        *,
        default_target: str,
        auto_scan: bool,
    ) -> None:
        self.default_target = default_target
        self.auto_scan = auto_scan
        super().__init__(server_address, handler_cls)


class _RepoReadyHandler(BaseHTTPRequestHandler):
    server: _RepoReadyHTTPServer

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return

    def _is_local_host_and_origin(self) -> bool:
        host = self.headers.get("Host", "")
        host_name = host.split(":")[0].lower()
        if host_name not in {"127.0.0.1", "localhost"}:
            return False
        origin = self.headers.get("Origin")
        if origin:
            parsed = urlparse(origin)
            if (parsed.hostname or "").lower() not in {"127.0.0.1", "localhost"}:
                return False
        return True

    def _send_bytes(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8")

    def _read_json_body(self) -> dict[str, Any]:
        if self.headers.get("X-Repo-Ready-UI") != "1":
            raise PermissionError("Missing required UI header.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length < 0 or length > MAX_REQUEST_BYTES:
            raise ValueError("Request body too large.")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError(f"Invalid JSON body: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def do_GET(self) -> None:  # noqa: N802
        if not self._is_local_host_and_origin():
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden host or origin."})
            return
        try:
            path = urlparse(self.path).path
            if path in {"/", "/index.html"}:
                page = render_app_html(
                    version=__version__,
                    default_target=self.server.default_target,
                    auto_scan=self.server.auto_scan,
                )
                self._send_bytes(HTTPStatus.OK, page.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path == "/favicon.ico":
                self._send_bytes(HTTPStatus.OK, FAVICON_SVG.encode("utf-8"), "image/svg+xml; charset=utf-8")
                return
            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {"status": "ok", "version": __version__, "default_target": self.server.default_target},
                )
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
        except Exception as exc:  # noqa: BLE001
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Internal error: {exc}"})

    def do_POST(self) -> None:  # noqa: N802
        if not self._is_local_host_and_origin():
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden host or origin."})
            return
        path = urlparse(self.path).path
        try:
            body = self._read_json_body()
            if path == "/api/scan":
                self._send_json(HTTPStatus.OK, _execute_scan(body))
                return
            if path == "/api/export":
                content, ctype = _execute_export(body)
                self._send_bytes(HTTPStatus.OK, content.encode("utf-8"), ctype)
                return
            if path == "/api/browse":
                init = _strip_quotes(str(body.get("initial_dir") or ".")) or "."
                chosen = _pick_folder_dialog(init)
                self._send_json(HTTPStatus.OK, {"path": chosen, "cancelled": not bool(chosen)})
                return
            if path == "/api/fix":
                raw_target = _strip_quotes(str(body.get("target") or ".")) or "."
                if parse_github_url(raw_target) is not None:
                    raise ValueError("Starter files can only be created inside a local folder, not a GitHub URL.")
                author = str(body.get("author") or "Project Maintainers").strip() or "Project Maintainers"
                created = scaffold_missing(Path(raw_target).resolve(), author=author)
                self._send_json(HTTPStatus.OK, {"created": created})
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown API endpoint."})
        except PermissionError as exc:
            self._send_json(HTTPStatus.FORBIDDEN, {"error": str(exc)})
        except (FileNotFoundError, ValueError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})


def create_server(
    *,
    port: int = DEFAULT_PORT,
    default_target: str = ".",
    auto_scan: bool = False,
) -> _RepoReadyHTTPServer:
    """Create a localhost-only ThreadingHTTPServer bound to 127.0.0.1."""
    try:
        return _RepoReadyHTTPServer(
            ("127.0.0.1", port),
            _RepoReadyHandler,
            default_target=default_target,
            auto_scan=auto_scan,
        )
    except OSError:
        if port == 0:
            raise
        return _RepoReadyHTTPServer(
            ("127.0.0.1", 0),
            _RepoReadyHandler,
            default_target=default_target,
            auto_scan=auto_scan,
        )


def serve_ui(
    *,
    port: int = DEFAULT_PORT,
    default_target: str = ".",
    auto_scan: bool = False,
    open_browser: bool = True,
) -> int:
    """Start the localhost web UI and wait until interrupted."""
    server = create_server(port=port, default_target=default_target, auto_scan=auto_scan)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    print(f"repo-ready web app running at {url}", flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nrepo-ready web app stopped.")
    finally:
        server.server_close()
    return 0
