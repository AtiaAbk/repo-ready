"""Self-contained HTML/CSS/JS frontend for the repo-ready localhost web app."""

from __future__ import annotations

import html
import json


def render_app_html(
    *,
    version: str,
    default_target: str,
    auto_scan: bool = False,
) -> str:
    """Return the complete single-page web UI HTML with embedded initial state."""
    boot_config = json.dumps(
        {
            "version": version,
            "defaultTarget": default_target,
            "autoScan": auto_scan,
        }
    ).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>repo-ready — Safe Folder &amp; Repository Checker</title>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Crect width='24' height='24' rx='6' fill='%234f46e5'/%3E%3Cpath d='M12 19s5-2.5 5-6.5V7l-5-2-5 2v5.5C7 16.5 12 19 12 19z' fill='none' stroke='%23fff' stroke-width='1.8'/%3E%3Cpath d='m9.8 11.8 1.6 1.6 3-3' fill='none' stroke='%23fff' stroke-width='1.8' stroke-linecap='round'/%3E%3C/svg%3E">
<style>
  :root {{
    --bg: #f4f6fb;
    --surface: #ffffff;
    --surface-2: #f8fafc;
    --border: #e2e8f0;
    --text: #0f172a;
    --muted: #475569;
    --primary: #4f46e5;
    --primary-hover: #4338ca;
    --primary-soft: #eef2ff;
    --safe: #15803d;
    --safe-bg: #dcfce7;
    --safe-border: #86efac;
    --warn: #b45309;
    --warn-bg: #fef3c7;
    --warn-border: #fcd34d;
    --danger: #b91c1c;
    --danger-bg: #fee2e2;
    --danger-border: #fca5a5;
    --shadow: 0 4px 20px rgba(15, 23, 42, 0.06);
    --radius: 14px;
    --font: system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    --mono: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", Menlo, monospace;
  }}
  [data-theme="dark"] {{
    --bg: #0b1120;
    --surface: #111827;
    --surface-2: #1e293b;
    --border: #334155;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --primary: #6366f1;
    --primary-hover: #818cf8;
    --primary-soft: rgba(99, 102, 241, 0.16);
    --safe: #4ade80;
    --safe-bg: rgba(34, 197, 94, 0.14);
    --safe-border: rgba(74, 222, 128, 0.35);
    --warn: #fbbf24;
    --warn-bg: rgba(245, 158, 11, 0.14);
    --warn-border: rgba(251, 191, 36, 0.35);
    --danger: #f87171;
    --danger-bg: rgba(239, 68, 68, 0.15);
    --danger-border: rgba(248, 113, 113, 0.35);
    --shadow: 0 8px 28px rgba(0, 0, 0, 0.35);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: var(--font);
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  .topbar {{
    position: sticky;
    top: 0;
    z-index: 20;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 0.85rem 1.5rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 0.75rem;
  }}
  .logo {{
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: linear-gradient(135deg, #4f46e5, #06b6d4);
    display: grid;
    place-items: center;
    color: #fff;
    flex-shrink: 0;
  }}
  .brand-title {{ font-weight: 700; font-size: 1.1rem; letter-spacing: -0.01em; }}
  .brand-sub {{ font-size: 0.82rem; color: var(--muted); }}
  .topbar-actions {{ display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; }}
  .container {{
    max-width: 1120px;
    margin: 1.75rem auto 3rem;
    padding: 0 1.25rem;
  }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    padding: 1.5rem;
    margin-bottom: 1.25rem;
  }}
  .section-title {{
    font-size: 1.05rem;
    font-weight: 700;
    margin: 0 0 0.35rem;
  }}
  .section-sub {{
    font-size: 0.9rem;
    color: var(--muted);
    margin: 0 0 1rem;
  }}
  .input-row {{
    display: flex;
    gap: 0.65rem;
    flex-wrap: wrap;
  }}
  .text-input {{
    flex: 1 1 320px;
    padding: 0.78rem 1rem;
    border: 1.5px solid var(--border);
    border-radius: 10px;
    background: var(--surface-2);
    color: var(--text);
    font-size: 0.98rem;
    font-family: var(--font);
    outline: none;
    transition: border-color 0.15s;
  }}
  .text-input:focus {{ border-color: var(--primary); }}
  .btn {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.45rem;
    padding: 0.72rem 1.1rem;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    font-family: var(--font);
    font-size: 0.92rem;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.15s, border-color 0.15s, transform 0.05s;
  }}
  .btn:hover {{ background: var(--surface-2); }}
  .btn:active {{ transform: translateY(1px); }}
  .btn:disabled {{ opacity: 0.55; cursor: not-allowed; }}
  .btn-primary {{
    background: var(--primary);
    border-color: var(--primary);
    color: #fff;
    padding: 0.8rem 1.5rem;
    font-size: 0.98rem;
  }}
  .btn-primary:hover {{ background: var(--primary-hover); border-color: var(--primary-hover); }}
  .btn-sm {{ padding: 0.42rem 0.78rem; font-size: 0.82rem; border-radius: 8px; }}
  .chips {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
    margin-top: 0.75rem;
  }}
  .chip-label {{ font-size: 0.8rem; color: var(--muted); font-weight: 600; }}
  .chip {{
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--muted);
    padding: 0.28rem 0.65rem;
    border-radius: 999px;
    font-size: 0.8rem;
    cursor: pointer;
  }}
  .chip:hover {{ border-color: var(--primary); color: var(--text); }}
  .mode-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 0.85rem;
    margin-top: 1.15rem;
  }}
  .mode-card {{
    border: 2px solid var(--border);
    border-radius: 12px;
    padding: 1rem 1.1rem;
    cursor: pointer;
    background: var(--surface-2);
    transition: border-color 0.15s, background 0.15s;
    display: flex;
    gap: 0.75rem;
    align-items: flex-start;
  }}
  .mode-card.active {{
    border-color: var(--primary);
    background: var(--primary-soft);
  }}
  .mode-card input {{ margin-top: 0.25rem; accent-color: var(--primary); }}
  .mode-title {{ font-weight: 700; font-size: 0.95rem; margin-bottom: 0.2rem; }}
  .mode-desc {{ font-size: 0.84rem; color: var(--muted); }}
  .options-box {{
    margin-top: 1rem;
    padding: 0.95rem 1.1rem;
    border: 1px solid var(--border);
    border-radius: 10px;
    background: var(--surface-2);
  }}
  .options-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 0.65rem 1.2rem;
    margin-top: 0.55rem;
  }}
  .check-opt {{
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.88rem;
    cursor: pointer;
  }}
  .check-opt input {{ accent-color: var(--primary); width: 16px; height: 16px; }}
  .action-bar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    flex-wrap: wrap;
    margin-top: 1.25rem;
  }}
  .safe-note {{
    font-size: 0.84rem;
    color: var(--muted);
    display: flex;
    align-items: center;
    gap: 0.4rem;
  }}
  .hidden {{ display: none !important; }}
  .verdict {{
    border-radius: var(--radius);
    padding: 1.25rem 1.5rem;
    border: 1.5px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    flex-wrap: wrap;
    margin-bottom: 1.25rem;
  }}
  .verdict.safe {{ background: var(--safe-bg); border-color: var(--safe-border); }}
  .verdict.warning {{ background: var(--warn-bg); border-color: var(--warn-border); }}
  .verdict.danger {{ background: var(--danger-bg); border-color: var(--danger-border); }}
  .verdict-title {{ font-size: 1.2rem; font-weight: 800; margin: 0 0 0.2rem; }}
  .verdict.safe .verdict-title {{ color: var(--safe); }}
  .verdict.warning .verdict-title {{ color: var(--warn); }}
  .verdict.danger .verdict-title {{ color: var(--danger); }}
  .verdict-sub {{ margin: 0; font-size: 0.94rem; color: var(--text); }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 1rem;
    margin-bottom: 1.25rem;
  }}
  .kpi-card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1.1rem 1.25rem;
    box-shadow: var(--shadow);
  }}
  .kpi-label {{ font-size: 0.8rem; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; }}
  .kpi-val {{ font-size: 1.7rem; font-weight: 800; margin-top: 0.3rem; display: flex; align-items: center; gap: 0.6rem; }}
  .kpi-sub {{ font-size: 0.84rem; color: var(--muted); margin-top: 0.25rem; word-break: break-word; }}
  .ring-wrap {{ display: flex; align-items: center; gap: 0.9rem; margin-top: 0.25rem; }}
  .grade-pill {{
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.85rem;
    font-weight: 700;
    color: #fff;
  }}
  .toolbar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    flex-wrap: wrap;
    margin-bottom: 1rem;
  }}
  .tabs {{ display: flex; gap: 0.4rem; flex-wrap: wrap; }}
  .tab {{
    padding: 0.4rem 0.8rem;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--muted);
    font-size: 0.83rem;
    font-weight: 600;
    cursor: pointer;
  }}
  .tab.active {{ background: var(--primary); color: #fff; border-color: var(--primary); }}
  .check-list {{ display: flex; flex-direction: column; gap: 0.7rem; }}
  .check-item {{
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 0.95rem 1.1rem;
    background: var(--surface-2);
  }}
  .check-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    flex-wrap: wrap;
  }}
  .check-left {{ display: flex; align-items: center; gap: 0.65rem; flex-wrap: wrap; }}
  .pill {{
    display: inline-block;
    padding: 0.18rem 0.58rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 700;
  }}
  .pill-pass {{ background: var(--safe-bg); color: var(--safe); }}
  .pill-fail {{ background: var(--danger-bg); color: var(--danger); }}
  .pill-high {{ background: var(--danger-bg); color: var(--danger); }}
  .pill-medium {{ background: var(--warn-bg); color: var(--warn); }}
  .pill-cat {{ background: var(--primary-soft); color: var(--primary); }}
  .check-name {{ font-weight: 700; font-size: 0.96rem; }}
  .check-score {{ font-weight: 700; font-size: 0.9rem; color: var(--muted); }}
  .check-msg {{ margin: 0.45rem 0 0; font-size: 0.9rem; }}
  .check-hint {{
    margin: 0.45rem 0 0;
    padding: 0.55rem 0.75rem;
    border-radius: 8px;
    background: var(--surface);
    border-left: 3px solid var(--warn);
    font-size: 0.85rem;
    color: var(--muted);
  }}
  .finding-row {{
    border: 1px solid var(--danger-border);
    background: var(--danger-bg);
    border-radius: 10px;
    padding: 0.85rem 1rem;
    margin-bottom: 0.65rem;
  }}
  .finding-row.medium {{ border-color: var(--warn-border); background: var(--warn-bg); }}
  .finding-head {{ display: flex; align-items: center; gap: 0.55rem; flex-wrap: wrap; font-size: 0.88rem; }}
  .code-box {{
    margin-top: 0.45rem;
    padding: 0.45rem 0.65rem;
    border-radius: 6px;
    background: var(--surface);
    border: 1px solid var(--border);
    font-family: var(--mono);
    font-size: 0.82rem;
    overflow-x: auto;
  }}
  .error-box {{
    border: 1px solid var(--danger-border);
    background: var(--danger-bg);
    color: var(--danger);
    padding: 0.9rem 1.1rem;
    border-radius: 10px;
    margin-bottom: 1rem;
    font-weight: 600;
  }}
  .spinner {{
    width: 18px;
    height: 18px;
    border: 2.5px solid rgba(255,255,255,0.35);
    border-top-color: #fff;
    border-radius: 50%;
    animation: spin 0.7s linear infinite;
  }}
  @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
  .modal-backdrop {{
    position: fixed;
    inset: 0;
    background: rgba(15, 23, 42, 0.55);
    display: grid;
    place-items: center;
    z-index: 50;
    padding: 1rem;
  }}
  .modal {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    max-width: 540px;
    width: 100%;
    padding: 1.4rem;
    box-shadow: var(--shadow);
  }}
  .modal h2 {{ margin: 0 0 0.5rem; font-size: 1.15rem; }}
  .modal-actions {{ display: flex; justify-content: flex-end; gap: 0.6rem; margin-top: 1.1rem; }}
  code {{ font-family: var(--mono); font-size: 0.88em; }}
</style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <div class="logo" aria-hidden="true">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
          <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
          <path d="m9 12 2 2 4-4"/>
        </svg>
      </div>
      <div>
        <div class="brand-title">repo-ready <span style="font-weight:500;font-size:0.8rem;color:var(--muted)">v{html.escape(version)}</span></div>
        <div class="brand-sub">Safe Folder &amp; GitHub Checker &mdash; Read-Only, Zero Setup</div>
      </div>
    </div>
    <div class="topbar-actions">
      <button class="btn btn-sm" id="helpBtn" type="button">How it works</button>
      <button class="btn btn-sm" id="themeBtn" type="button">Dark mode</button>
    </div>
  </header>

  <main class="container">
    <section class="card">
      <h1 class="section-title">1. Pick a folder or paste a GitHub link</h1>
      <p class="section-sub">Inspect any downloaded folder, project directory, or public GitHub repository safely before opening or running code.</p>

      <div class="input-row">
        <input id="targetInput" class="text-input" type="text"
          placeholder="Paste a folder path (e.g. C:\\Users\\...\\project) or https://github.com/owner/repo"
          value="{html.escape(default_target)}">
        <button id="browseBtn" class="btn" type="button">Browse Folder&hellip;</button>
      </div>

      <div class="chips" id="quickChips">
        <span class="chip-label">Quick pick:</span>
        <button class="chip" type="button" data-target=".">Current Folder</button>
        <button class="chip" type="button" data-target="https://github.com/AtiaAbk/repo-ready">Sample GitHub Repo</button>
      </div>

      <h2 class="section-title" style="margin-top:1.3rem;">2. Choose what to check</h2>
      <div class="mode-grid">
        <label class="mode-card" id="modeAgentCard">
          <input type="radio" name="scanMode" value="agent_only">
          <div>
            <div class="mode-title">Quick AI &amp; MCP Safety Check</div>
            <div class="mode-desc">Best before trusting downloaded AI prompts, skills, or MCP tools (<code>AGENTS.md</code>, <code>CLAUDE.md</code>, <code>SKILL.md</code>, <code>mcp.json</code>).</div>
          </div>
        </label>
        <label class="mode-card active" id="modeFullCard">
          <input type="radio" name="scanMode" value="full" checked>
          <div>
            <div class="mode-title">Full Safety &amp; Project Health Report</div>
            <div class="mode-desc">Checks AI &amp; MCP safety, leaked secrets, active Git hooks, docs, license, CI, and tests — gives a 0&ndash;100 score.</div>
          </div>
        </label>
      </div>

      <div class="options-box" id="fullOptionsBox">
        <div style="font-weight:700;font-size:0.86rem;">Customize Full Report Checks (optional)</div>
        <div class="options-grid">
          <label class="check-opt"><input type="checkbox" id="optSecrets" checked> Leaked secrets &amp; Git hooks</label>
          <label class="check-opt"><input type="checkbox" id="optAgent" checked> AI agent &amp; MCP config safety</label>
          <label class="check-opt"><input type="checkbox" id="optDocs" checked> Docs &amp; community files</label>
          <label class="check-opt"><input type="checkbox" id="optQuality" checked> Tests, CI &amp; .gitignore</label>
          <label class="check-opt" style="white-space:nowrap;">
            <span>Passing score goal:</span>
            <select id="failUnderSelect" style="padding:0.25rem 0.45rem;border-radius:6px;border:1px solid var(--border);background:var(--surface);color:var(--text);">
              <option value="">Any (informational)</option>
              <option value="70">70%+ (Good)</option>
              <option value="80" selected>80%+ (Recommended)</option>
              <option value="95">95%+ (Strict A+)</option>
            </select>
          </label>
        </div>
      </div>

      <div class="action-bar">
        <div class="safe-note">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>
          </svg>
          Read-only scan &mdash; never runs scripts inside the target folder.
        </div>
        <div style="display:flex;gap:0.6rem;flex-wrap:wrap;">
          <button id="fixOpenBtn" class="btn hidden" type="button">Create Missing Starter Files&hellip;</button>
          <button id="scanBtn" class="btn btn-primary" type="button">Scan Now</button>
        </div>
      </div>
    </section>

    <div id="errorBox" class="error-box hidden" role="alert"></div>

    <section id="resultsSection" class="hidden">
      <div id="verdictBanner" class="verdict safe">
        <div>
          <h2 id="verdictTitle" class="verdict-title">Looks Safe</h2>
          <p id="verdictSummary" class="verdict-sub"></p>
        </div>
        <div id="verdictActions"></div>
      </div>

      <div class="kpi-grid" id="kpiGrid"></div>

      <section class="card" id="findingsCard">
        <h2 class="section-title">Security Findings &amp; Risks</h2>
        <p class="section-sub">Detailed file locations and explanations for any risks found.</p>
        <div id="findingsList"></div>
      </section>

      <section class="card" id="checklistCard">
        <div class="toolbar">
          <div class="tabs" id="filterTabs">
            <button class="tab active" type="button" data-filter="all">All</button>
            <button class="tab" type="button" data-filter="fail">Needs Attention</button>
            <button class="tab" type="button" data-filter="pass">Passed</button>
            <button class="tab" type="button" data-filter="security">Security</button>
            <button class="tab" type="button" data-filter="docs">Docs &amp; Setup</button>
          </div>
          <div style="display:flex;gap:0.4rem;flex-wrap:wrap;">
            <button class="btn btn-sm" type="button" data-export="html">Download HTML</button>
            <button class="btn btn-sm" type="button" data-export="markdown">Download Markdown</button>
            <button class="btn btn-sm" type="button" data-export="json">Download JSON</button>
            <button class="btn btn-sm" type="button" data-export="sarif">Download SARIF</button>
            <button class="btn btn-sm hidden" id="badgeExportBtn" type="button" data-export="badge">Download SVG Badge</button>
            <button class="btn btn-sm" id="copyBtn" type="button">Copy Summary</button>
          </div>
        </div>
        <div id="checkList" class="check-list"></div>
      </section>
    </section>
  </main>

  <div id="helpModal" class="modal-backdrop hidden" role="dialog" aria-modal="true">
    <div class="modal">
      <h2>How repo-ready works</h2>
      <p style="font-size:0.92rem;color:var(--muted);">
        <code>repo-ready</code> checks a folder or GitHub link safely before you open or run anything inside it:
      </p>
      <ul style="font-size:0.9rem;padding-left:1.2rem;line-height:1.6;">
        <li><strong>Read-only &amp; safe:</strong> It only reads text files and JSON configs. It never runs code, installers, or Git hooks.</li>
        <li><strong>AI &amp; MCP protection:</strong> Catches hidden Unicode tricks, prompt overrides, hidden HTML comments, risky shell commands (like <code>curl | bash</code> or PowerShell <code>iex</code>), unpinned <code>npx</code>/<code>uvx</code> runners, and hardcoded API keys.</li>
        <li><strong>Project health (0&ndash;100):</strong> Verifies README, License, Security Policy, Contributing guide, tests, CI, <code>.gitignore</code>, and secret hygiene.</li>
      </ul>
      <div class="modal-actions">
        <button id="helpCloseBtn" class="btn btn-primary btn-sm" type="button">Got it</button>
      </div>
    </div>
  </div>

  <div id="fixModal" class="modal-backdrop hidden" role="dialog" aria-modal="true">
    <div class="modal">
      <h2>Create Missing Starter Files</h2>
      <p style="font-size:0.9rem;color:var(--muted);">
        Creates missing open-source starter files (like <code>LICENSE</code>, <code>.gitignore</code>, <code>SECURITY.md</code>, <code>CONTRIBUTING.md</code>, and templates) in the local folder. Existing files are <strong>never</strong> overwritten.
      </p>
      <label style="display:block;font-size:0.86rem;font-weight:600;margin-top:0.75rem;">
        Your Name / Organization (for MIT License):
        <input id="fixAuthorInput" class="text-input" style="width:100%;margin-top:0.35rem;" type="text" value="Project Maintainers">
      </label>
      <div class="modal-actions">
        <button id="fixCancelBtn" class="btn btn-sm" type="button">Cancel</button>
        <button id="fixConfirmBtn" class="btn btn-primary btn-sm" type="button">Create Missing Files</button>
      </div>
    </div>
  </div>

  <script id="boot-config" type="application/json">{boot_config}</script>
  <script>
  (() => {{
    const cfg = JSON.parse(document.getElementById("boot-config").textContent);
    const $ = (id) => document.getElementById(id);

    const targetInput = $("targetInput");
    const browseBtn = $("browseBtn");
    const scanBtn = $("scanBtn");
    const fixOpenBtn = $("fixOpenBtn");
    const errorBox = $("errorBox");
    const resultsSection = $("resultsSection");
    const fullOptionsBox = $("fullOptionsBox");

    let lastRequest = null;
    let lastData = null;
    let activeFilter = "all";

    const PLAIN_EXPLANATIONS = {{
      readme: "Explains what the project does and how to use it.",
      license: "States legal permission for how people can use or share the code.",
      contributing: "Guides contributors on setting up and testing changes.",
      changelog: "Lists notable changes across releases.",
      code_of_conduct: "Sets welcoming standards for project contributors.",
      security_policy: "Tells users how to privately report security issues.",
      github_templates: "Provides bug report and pull request forms for contributors.",
      ci_workflow: "Runs automated checks on code changes.",
      tests: "Automated test suite to verify the software behaves properly.",
      gitignore: "Keeps temporary files and local .env secrets out of Git.",
      secrets: "Scans for committed API keys, private keys, .env files, and active Git hooks.",
      agent_security: "Scans AI instruction files (AGENTS.md, CLAUDE.md, SKILL.md) and MCP configs for hidden traps."
    }};

    function escapeHtml(value) {{
      return String(value ?? "").replace(/[&<>"']/g, (ch) => ({{
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
      }}[ch]));
    }}

    function showError(msg) {{
      errorBox.textContent = msg;
      errorBox.classList.remove("hidden");
    }}

    function clearError() {{
      errorBox.textContent = "";
      errorBox.classList.add("hidden");
    }}

    function currentMode() {{
      return document.querySelector('input[name="scanMode"]:checked').value;
    }}

    function syncModeCards() {{
      const isAgent = currentMode() === "agent_only";
      $("modeAgentCard").classList.toggle("active", isAgent);
      $("modeFullCard").classList.toggle("active", !isAgent);
      fullOptionsBox.classList.toggle("hidden", isAgent);
    }}

    document.querySelectorAll('input[name="scanMode"]').forEach((el) => {{
      el.addEventListener("change", syncModeCards);
    }});

    function renderRecentChips() {{
      const container = $("quickChips");
      container.querySelectorAll(".recent-chip").forEach((el) => el.remove());
      let recents = [];
      try {{ recents = JSON.parse(localStorage.getItem("repo_ready_recent") || "[]"); }} catch (_) {{}}
      recents.slice(0, 3).forEach((path) => {{
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "chip recent-chip";
        btn.textContent = path.length > 34 ? "…" + path.slice(-31) : path;
        btn.title = path;
        btn.dataset.target = path;
        container.appendChild(btn);
      }});
    }}

    function saveRecent(target) {{
      if (!target || target === ".") return;
      try {{
        let recents = JSON.parse(localStorage.getItem("repo_ready_recent") || "[]");
        recents = [target, ...recents.filter((x) => x !== target)].slice(0, 5);
        localStorage.setItem("repo_ready_recent", JSON.stringify(recents));
        renderRecentChips();
      }} catch (_) {{}}
    }}

    $("quickChips").addEventListener("click", (e) => {{
      const btn = e.target.closest("button[data-target]");
      if (btn) {{
        targetInput.value = btn.dataset.target;
        targetInput.focus();
      }}
    }});

    $("themeBtn").addEventListener("click", () => {{
      const root = document.documentElement;
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      $("themeBtn").textContent = next === "dark" ? "Light mode" : "Dark mode";
    }});

    $("helpBtn").addEventListener("click", () => $("helpModal").classList.remove("hidden"));
    $("helpCloseBtn").addEventListener("click", () => $("helpModal").classList.add("hidden"));
    $("helpModal").addEventListener("click", (e) => {{
      if (e.target === $("helpModal")) $("helpModal").classList.add("hidden");
    }});

    browseBtn.addEventListener("click", async () => {{
      clearError();
      browseBtn.disabled = true;
      const oldText = browseBtn.textContent;
      browseBtn.textContent = "Opening picker…";
      try {{
        const res = await fetch("/api/browse", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json", "X-Repo-Ready-UI": "1" }},
          body: JSON.stringify({{ initial_dir: targetInput.value.trim() || "." }})
        }});
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Could not open folder picker.");
        if (data.path) targetInput.value = data.path;
      }} catch (err) {{
        showError(err.message);
      }} finally {{
        browseBtn.disabled = false;
        browseBtn.textContent = oldText;
      }}
    }});

    function collectIgnoreList() {{
      const ignore = [];
      if (!$("optSecrets").checked) ignore.push("secrets");
      if (!$("optAgent").checked) ignore.push("agent_security");
      if (!$("optDocs").checked) {{
        ignore.push("readme", "license", "contributing", "changelog", "code_of_conduct", "security_policy", "github_templates");
      }}
      if (!$("optQuality").checked) {{
        ignore.push("ci_workflow", "tests", "gitignore");
      }}
      return ignore;
    }}

    function gradeColor(grade) {{
      if (grade === "A+" || grade === "A") return "#16a34a";
      if (grade === "B") return "#2563eb";
      if (grade === "C") return "#d97706";
      return "#dc2626";
    }}

    function renderFindings(findings) {{
      const card = $("findingsCard");
      const list = $("findingsList");
      if (!findings || findings.length === 0) {{
        card.classList.add("hidden");
        list.innerHTML = "";
        return;
      }}
      card.classList.remove("hidden");
      list.innerHTML = findings.map((f) => {{
        const sev = String(f.severity || "medium").toLowerCase();
        const loc = f.line ? `${{f.file}}:${{f.line}}` : (f.file || ".");
        const snippetHtml = f.snippet ? `<div class="code-box">${{escapeHtml(f.snippet)}}</div>` : "";
        return `<div class="finding-row ${{sev === "medium" ? "medium" : ""}}">
          <div class="finding-head">
            <span class="pill ${{sev === "high" ? "pill-high" : "pill-medium"}}">${{escapeHtml(sev.toUpperCase())}}</span>
            <code>${{escapeHtml(loc)}}</code>
            <span class="pill pill-cat">${{escapeHtml(f.rule || "finding")}}</span>
          </div>
          <div style="margin-top:0.35rem;font-size:0.9rem;">${{escapeHtml(f.message)}}</div>
          ${{snippetHtml}}
        </div>`;
      }}).join("");
    }}

    function renderChecks(results) {{
      const list = $("checkList");
      const filtered = (results || []).filter((r) => {{
        if (activeFilter === "fail") return !r.passed;
        if (activeFilter === "pass") return r.passed;
        if (activeFilter === "security") return r.category === "security" || r.category === "ai-security";
        if (activeFilter === "docs") return r.category === "docs" || r.category === "community" || r.category === "quality";
        return true;
      }});
      if (filtered.length === 0) {{
        list.innerHTML = `<div class="check-item" style="text-align:center;color:var(--muted);">No items match this filter.</div>`;
        return;
      }}
      list.innerHTML = filtered.map((r) => {{
        const explain = PLAIN_EXPLANATIONS[r.id] || "";
        const hint = !r.passed && r.hint ? `<div class="check-hint"><strong>How to fix:</strong> ${{escapeHtml(r.hint)}}</div>` : "";
        return `<div class="check-item">
          <div class="check-top">
            <div class="check-left">
              <span class="pill ${{r.passed ? "pill-pass" : "pill-fail"}}">${{r.passed ? "PASS" : "NEEDS FIX"}}</span>
              <span class="check-name">${{escapeHtml(r.title)}}</span>
              <span class="pill pill-cat">${{escapeHtml(r.category)}}</span>
            </div>
            <span class="check-score">${{r.points}} / ${{r.max_points}} pts</span>
          </div>
          <p class="check-msg">${{escapeHtml(r.message)}} <span style="color:var(--muted);font-size:0.84rem;">&mdash; ${{escapeHtml(explain)}}</span></p>
          ${{hint}}
        </div>`;
      }}).join("");
    }}

    function renderReport(data) {{
      lastData = data;
      resultsSection.classList.remove("hidden");

      const banner = $("verdictBanner");
      banner.className = `verdict ${{data.verdict.level}}`;
      $("verdictTitle").textContent = data.verdict.title;
      $("verdictSummary").textContent = data.verdict.summary;

      const isAudit = data.mode === "audit";
      $("checklistCard").classList.toggle("hidden", !isAudit);
      $("badgeExportBtn").classList.toggle("hidden", !isAudit);

      const canFix = isAudit && !data.is_remote && data.report.results.some((r) => !r.passed && ["readme","license","contributing","changelog","code_of_conduct","security_policy","github_templates","gitignore"].includes(r.id));
      fixOpenBtn.classList.toggle("hidden", !canFix);
      $("verdictActions").innerHTML = canFix
        ? `<button class="btn btn-sm" id="bannerFixBtn" type="button">Auto-Create Missing Files</button>`
        : "";
      const bannerFixBtn = $("bannerFixBtn");
      if (bannerFixBtn) bannerFixBtn.addEventListener("click", () => $("fixModal").classList.remove("hidden"));

      const kpiGrid = $("kpiGrid");
      if (isAudit) {{
        const rep = data.report;
        const pct = rep.max_score ? Math.round((rep.score / rep.max_score) * 100) : 0;
        const circ = 2 * Math.PI * 22;
        const dash = (pct / 100) * circ;
        const gColor = gradeColor(rep.grade);
        const secChecks = rep.results.filter((r) => r.id === "secrets" || r.id === "agent_security");
        const secClean = secChecks.every((r) => r.passed);
        const allFindings = rep.results.flatMap((r) => r.findings || []);

        kpiGrid.innerHTML = `
          <div class="kpi-card">
            <div class="kpi-label">Overall Health Score</div>
            <div class="ring-wrap">
              <svg width="56" height="56" viewBox="0 0 56 56">
                <circle cx="28" cy="28" r="22" fill="none" stroke="var(--border)" stroke-width="6"/>
                <circle cx="28" cy="28" r="22" fill="none" stroke="${{gColor}}" stroke-width="6"
                  stroke-dasharray="${{dash.toFixed(1)}} ${{circ.toFixed(1)}}" stroke-linecap="round"
                  transform="rotate(-90 28 28)"/>
              </svg>
              <div>
                <div class="kpi-val" style="margin:0;">${{rep.score}}/${{rep.max_score}}</div>
                <span class="grade-pill" style="background:${{gColor}}">Grade ${{escapeHtml(rep.grade)}}</span>
              </div>
            </div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Safety Status</div>
            <div class="kpi-val" style="color:${{secClean ? "var(--safe)" : "var(--danger)"}}">${{secClean ? "Clean" : `${{allFindings.length}} Risk(s)`}}</div>
            <div class="kpi-sub">${{secClean ? "No leaked secrets, active Git hooks, or AI traps detected." : "Review Security Findings below before running code."}}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Checklist Summary</div>
            <div class="kpi-val">${{rep.passed}} / ${{rep.results.length}}</div>
            <div class="kpi-sub">${{rep.failed === 0 ? "Every check passed!" : `${{rep.failed}} item(s) can be improved.`}}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Scanned Target</div>
            <div class="kpi-val" style="font-size:1.1rem;">${{data.duration_ms}} ms</div>
            <div class="kpi-sub">${{escapeHtml(data.target)}}</div>
          </div>`;
        renderFindings(allFindings);
        renderChecks(rep.results);
      }} else {{
        const clean = data.findings.length === 0;
        kpiGrid.innerHTML = `
          <div class="kpi-card">
            <div class="kpi-label">AI &amp; MCP Safety</div>
            <div class="kpi-val" style="color:${{clean ? "var(--safe)" : "var(--danger)"}}">${{clean ? "Clean" : `${{data.findings.length}} Risk(s)`}}</div>
            <div class="kpi-sub">${{clean ? "No unsafe instructions or MCP issues found." : "Do not trust or execute until reviewed."}}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">AI / MCP Files Scanned</div>
            <div class="kpi-val">${{data.files_scanned}}</div>
            <div class="kpi-sub">AGENTS.md, CLAUDE.md, SKILL.md, mcp.json, etc.</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Scanned Target</div>
            <div class="kpi-val" style="font-size:1.1rem;">${{data.duration_ms}} ms</div>
            <div class="kpi-sub">${{escapeHtml(data.target)}}</div>
          </div>`;
        renderFindings(data.findings);
      }}
    }}

    async function runScan() {{
      clearError();
      const target = targetInput.value.trim() || ".";
      const agentOnly = currentMode() === "agent_only";
      const failVal = $("failUnderSelect").value;
      const payload = {{
        target,
        agent_only: agentOnly,
        ignore: agentOnly ? [] : collectIgnoreList(),
        fail_under: (!agentOnly && failVal) ? Number(failVal) : null
      }};
      lastRequest = payload;

      scanBtn.disabled = true;
      scanBtn.innerHTML = `<span class="spinner"></span> Scanning safely…`;
      try {{
        const res = await fetch("/api/scan", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json", "X-Repo-Ready-UI": "1" }},
          body: JSON.stringify(payload)
        }});
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Scan failed.");
        saveRecent(target);
        renderReport(data);
      }} catch (err) {{
        lastData = null;
        resultsSection.classList.add("hidden");
        fixOpenBtn.classList.add("hidden");
        showError(err.message);
      }} finally {{
        scanBtn.disabled = false;
        scanBtn.textContent = "Scan Now";
      }}
    }}

    scanBtn.addEventListener("click", runScan);
    targetInput.addEventListener("keydown", (e) => {{
      if (e.key === "Enter") runScan();
    }});

    $("filterTabs").addEventListener("click", (e) => {{
      const btn = e.target.closest("button[data-filter]");
      if (!btn || !lastData || lastData.mode !== "audit") return;
      activeFilter = btn.dataset.filter;
      $("filterTabs").querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t === btn));
      renderChecks(lastData.report.results);
    }});

    document.querySelectorAll("button[data-export]").forEach((btn) => {{
      btn.addEventListener("click", async () => {{
        if (!lastRequest) return;
        clearError();
        try {{
          const res = await fetch("/api/export", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json", "X-Repo-Ready-UI": "1" }},
            body: JSON.stringify({{ ...lastRequest, format: btn.dataset.export }})
          }});
          if (!res.ok) {{
            const err = await res.json();
            throw new Error(err.error || "Export failed.");
          }}
          const blob = await res.blob();
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          const extMap = {{ html: "html", markdown: "md", json: "json", sarif: "sarif", badge: "svg" }};
          a.href = url;
          a.download = `repo-ready-report.${{extMap[btn.dataset.export] || "txt"}}`;
          document.body.appendChild(a);
          a.click();
          a.remove();
          URL.revokeObjectURL(url);
        }} catch (err) {{
          showError(err.message);
        }}
      }});
    }});

    $("copyBtn").addEventListener("click", async () => {{
      if (!lastRequest) return;
      try {{
        const res = await fetch("/api/export", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json", "X-Repo-Ready-UI": "1" }},
          body: JSON.stringify({{ ...lastRequest, format: "markdown" }})
        }});
        const txt = await res.text();
        await navigator.clipboard.writeText(txt);
        const old = $("copyBtn").textContent;
        $("copyBtn").textContent = "Copied!";
        setTimeout(() => {{ $("copyBtn").textContent = old; }}, 1600);
      }} catch (err) {{
        showError("Could not copy to clipboard.");
      }}
    }});

    fixOpenBtn.addEventListener("click", () => $("fixModal").classList.remove("hidden"));
    $("fixCancelBtn").addEventListener("click", () => $("fixModal").classList.add("hidden"));
    $("fixConfirmBtn").addEventListener("click", async () => {{
      if (!lastRequest) return;
      $("fixConfirmBtn").disabled = true;
      try {{
        const res = await fetch("/api/fix", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json", "X-Repo-Ready-UI": "1" }},
          body: JSON.stringify({{
            target: lastRequest.target,
            author: $("fixAuthorInput").value.trim() || "Project Maintainers"
          }})
        }});
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Could not create files.");
        $("fixModal").classList.add("hidden");
        await runScan();
      }} catch (err) {{
        showError(err.message);
      }} finally {{
        $("fixConfirmBtn").disabled = false;
      }}
    }});

    renderRecentChips();
    syncModeCards();
    if (cfg.autoScan) runScan();
  }})();
  </script>
</body>
</html>
"""
