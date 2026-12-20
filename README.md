<p align="center"><img src="docs/astra.svg" width="100%" alt="Astra MCP · Local context tools for Codex"></p>

<p align="center">
  <a href="https://github.com/akley-design/astra-mcp/actions/workflows/checks.yml"><img src="https://github.com/akley-design/astra-mcp/actions/workflows/checks.yml/badge.svg" alt="Checks"></a>
  <img src="https://img.shields.io/badge/Python-3.12-5165c7" alt="Python 3.12">
  <img src="https://img.shields.io/badge/MCP-stdio-147c71" alt="MCP stdio">
  <img src="https://img.shields.io/badge/Windows-CLI-273659" alt="Windows CLI">
</p>

<p align="center"><a href="README.md">English</a> · <a href="README.ru.md">Русский</a> · <a href="skills/">Skills</a> · <a href="check.py">Benchmarks</a></p>

**Astra MCP** gives Codex five local tools for exploring a codebase, reading changes and diagnosing long logs. It runs over stdio with no separate API key.

> **Try it in Codex**
>
> Use Astra to find the first failure in `build.log`. Show the five lines around it and tell me which errors repeat.

## Quick start

Run in PowerShell with Git, Python 3.12 and Codex CLI installed. Pick a permanent location for the clone.

```powershell
git clone https://github.com/akley-design/astra-mcp.git
cd astra-mcp
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "mcp>=1.25,<2"
.\.venv\Scripts\python.exe -I check.py
codex mcp add astra -- "$PWD\.venv\Scripts\python.exe" -I "$PWD\server.py"
codex mcp get astra
```

Start a new Codex session in the project you want to inspect. The server uses its process working directory. Opening a whole drive or your home directory is intentionally unsupported. To unregister, run `codex mcp remove astra`.

### GPT-6.1 Terra

After setup, double-click **Terra.cmd** and choose a project, or run `python -I astra.py --terra "C:\path\to\project"`. This selects `gpt-6.1-terra` for one session and inherits your reasoning effort. The launcher requests concise answers and disables CapCut for that session. Add `--full` for detailed answers and global plugins. The same five MCP tools and any installed Astra skills are shared across models.

## Five tools

| Tool | Best for | Example arguments |
| --- | --- | --- |
| **survey** | Find a literal or list files | `{"query":"def page","suffix":".py"}` |
| **outline** | Locate Python definitions or likely declarations in other languages | `{"path":"server.py"}` |
| **excerpt** | Read numbered lines | `{"path":"server.py","start":10,"count":8}` |
| **bundle** | Track several ranges across edits | `{"ranges":[["server.py",1,12],["check.py",1,5]]}` |
| **diagnose** | Group identical diagnostics, with first occurrence and log tail | `{"path":"build.log"}` |

### Reading across edits

1. Call `bundle` with inclusive line ranges. Follow each `next` using `offset`, with the result ID as `known`.
2. Once you have all pages, save `snapshot`. After an edit, repeat the ranges with that value as `base`.
3. Apply a `delta` by line number, dropping rows marked `<past EOF>`. A `full` response replaces the entire selection. Keep the same base across pages.

The last 24 snapshots store paths, line counts and fingerprints in memory. Restarting clears them. A change outside the selection may go undetected.

## Reproducible examples

Run `.venv\Scripts\python.exe -I check.py` to start a real MCP client and server with temporary fixtures.

| Fixture | Original characters | Returned characters |
| --- | ---: | ---: |
| Python file → definition map | 14,054 | **60** |
| Repetitive log → diagnostics | 81,249 | **153** |
| One edited line → range delta | 1,498 | **110** |

These synthetic comparisons measure text length. They do not predict total tokens, subscription usage or cost. Outlines and diagnostics omit context by design. Read the source before making decisions.

<details>
<summary><strong>Optional Codex skills and global setup</strong></summary>

For the full integration, run `.venv\Scripts\python.exe -I setup_global.py install` **instead of** the registration command above. It expects existing `config.toml` and `AGENTS.md` files in your Codex home, with no existing Astra registration or custom skills.config entries.

It backs up both files, registers the server and installs [code navigation](skills/astra-code/SKILL.md), [log triage](skills/astra-logs/SKILL.md) and [review](skills/astra-review/SKILL.md). It disables detected duplicate skill paths, changes an explicit high verbosity setting to low and can enable experimental skill path compression in an existing features section. Review [the installer](setup_global.py) before use.

Run `.venv\Scripts\python.exe -I setup_global.py undo` to remove this integration. Keep custom edits outside managed blocks. Backups live under `astra-backups` in your Codex home.

</details>

<details>
<summary><strong>Limits, privacy and diagnostics</strong></summary>

- The server reads UTF-8 files up to 8 MiB. Search filters hidden and generated paths and caps file sizes, matches and scanned bytes. Inspect partial results before drawing conclusions.
- The server runs locally. Returned text is visible to your model. Filename filtering cannot detect secrets embedded in source files.
- `Usage.cmd` checks response counters from up to 20 recent local Codex session files. Cached input is a subset of input. Missing or inconsistent turns are excluded.
- `Astra.cmd` opens the optional CLI launcher with CapCut disabled. `Full.cmd` keeps global plugins and requests detailed output. `Compare.cmd` compares startup payloads.
- For local development run `python -m unittest discover` and `python -I check.py` inside the activated environment.

</details>
