# repo-ready
[![CI](https://github.com/AtiaAbk/repo-ready/actions/workflows/ci.yml/badge.svg)](https://github.com/AtiaAbk/repo-ready/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](pyproject.toml)

A safe, read-only tool that checks any downloaded folder or GitHub link **before** you open or run anything inside it. It looks for hidden AI prompt traps, unsafe commands, leaked passwords/keys, and missing project files — and shows an easy-to-read report in your browser.

**Nothing needs to be installed.** It uses only Python's built-in tools.

![repo-ready CLI terminal demo](assets/demo.svg)

---

## Step-by-Step Guide (No Installation Required)

### Step 1: Check that Python is on your computer
Open a terminal and paste this command, then press **Enter**:

```bash
python --version
```

*(On Mac or Linux, try `python3 --version` if `python` does not work.)*

If you see **Python 3.10 or higher** (for example `Python 3.12.4`), go to **Step 2**.  
If you don't have Python, install it once from [python.org/downloads](https://www.python.org/downloads/) *(on Windows, check the box **"Add Python to PATH"** during setup)*.

---

### Step 2: Download `repo-ready`
1. Click the green **`<> Code`** button at the top of this GitHub page and choose **Download ZIP**.
2. Unzip the downloaded folder anywhere on your computer (for example, Desktop or Downloads).

*(Or, if you use Git: run `git clone https://github.com/AtiaAbk/repo-ready.git`.)*

---

### Step 3: Open a terminal inside the `repo-ready` folder
- **Windows:** Open the unzipped `repo-ready` folder, click the address bar at the top, type `powershell`, and press **Enter**.
- **Mac:** Open **Terminal**, type `cd ` (with a space after `cd`), drag and drop the `repo-ready` folder into the Terminal window, and press **Enter**.
- **Linux:** Right-click inside the `repo-ready` folder and click **Open in Terminal**.

---

### Step 4: Copy, paste, and press Enter to launch the app

#### Windows (PowerShell)
```powershell
$env:PYTHONPATH="src"; python -m repo_ready --ui
```

*(Shortcut for Windows: you can also simply double-click **`Start_repo-ready_UI.bat`** inside the folder.)*

#### Windows (Command Prompt / `cmd`)
```bat
set "PYTHONPATH=src" && python -m repo_ready --ui
```

#### Mac / Linux (Terminal)
```bash
PYTHONPATH=src python3 -m repo_ready --ui
```

---

### Step 5: Check any folder or GitHub link in your browser
1. Your browser will open automatically at **`http://127.0.0.1:8765`**.
2. Click **Browse Folder…** to pick any folder on your computer, or paste a public GitHub link (for example `https://github.com/owner/repo`).
3. Pick what you want to run:
   - **Quick AI & MCP Safety Check** — best before trusting downloaded AI prompts or MCP files.
   - **Full Safety & Project Health Report** — checks safety, leaked secrets, and project files with a `0–100` score.
4. Click **Scan Now**.
5. When finished, close the browser tab and press **`Ctrl + C`** in the terminal window to stop the app.

---

## Optional: Scan Directly Inside the Terminal (No Browser)

If you prefer text output right inside the terminal instead of opening the browser UI, replace `"C:\path\to\folder"` with your folder path (or a `https://github.com/owner/repo` link):

**Windows (PowerShell):**
```powershell
# Guided step-by-step questions in the terminal
$env:PYTHONPATH="src"; python -m repo_ready --interactive

# Quick AI & MCP safety check on another folder
$env:PYTHONPATH="src"; python -m repo_ready "C:\path\to\folder" --agent-only

# Full safety & health check on another folder
$env:PYTHONPATH="src"; python -m repo_ready "C:\path\to\folder"
```

**Mac / Linux (Terminal):**
```bash
# Guided step-by-step questions in the terminal
PYTHONPATH=src python3 -m repo_ready --interactive

# Quick AI & MCP safety check on another folder
PYTHONPATH=src python3 -m repo_ready "/path/to/folder" --agent-only

# Full safety & health check on another folder
PYTHONPATH=src python3 -m repo_ready "/path/to/folder"
```

> **Tip:** Instead of typing a long folder path, type up to the space before `"..."`, drag and drop the folder straight into the terminal window, and press **Enter**.

---

## What It Checks

| Check | What it looks for | Points |
| :--- | :--- | :---: |
| **AI agent & MCP safety** | Hidden Unicode traps, prompt overrides, risky shell commands, hardcoded keys in `AGENTS.md`, `CLAUDE.md`, `SKILL.md`, `.cursorrules`, `mcp.json` | 10 |
| **Secret & risky file scan** | Committed `.env` or key files, active `.git/hooks/` scripts, and leaked API keys/tokens | 10 |
| **README** | Clear project description and valid inline relative links (`README.md`) | 10 |
| **License** | Permission file (`LICENSE`) | 15 |
| **Contributing guide** | `CONTRIBUTING.md` | 5 |
| **Changelog** | `CHANGELOG.md` / `NEWS.md` | 5 |
| **Code of conduct** | `CODE_OF_CONDUCT.md` | 5 |
| **Security policy** | `SECURITY.md` | 5 |
| **Issue & PR templates** | `.github/` templates | 10 |
| **CI workflow** | Automated checks config | 10 |
| **Test suite** | Test folder or test runner config | 10 |
| **`.gitignore`** | Rules keeping temporary files and `.env` secrets out of Git | 5 |

---

## License

[MIT](LICENSE) — created by [Atia Oishe (@AtiaAbk)](https://github.com/AtiaAbk). See [CONTRIBUTING.md](CONTRIBUTING.md) if you'd like to help improve `repo-ready`.
