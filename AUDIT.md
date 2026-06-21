# Security audit — claude-daily-report + ocean-dock

**Question:** does this tool (or its dependency) "report back anywhere" / steal data?
**Verdict:** **No.** No data-exfiltration or phone-home path exists. The whole system is
local-only. Audited 2026-06-21 by reading every source file across both repos plus an
adversarial multi-agent verification pass.

## Scope

- `claude-daily-report` — the skill itself (3 Python scripts + SKILL.md + .docx template)
- `ocean-dock` — the upstream dependency that actually reads your `~/.claude` session
  transcripts (the report calls `ocean_dock.session_store`)

The dependency matters most: it can read **all** your Claude Code transcripts (source code,
conversations, and any secrets that appeared in them), so any egress there would be serious.

## Findings

**No outbound network anywhere.**
- No `requests` / `urllib` / `httpx` / `aiohttp` / `socket` / `smtplib` / `ftplib` /
  `websocket` imports — anywhere. Import surface is stdlib + `typer` + `rich` + `jsonlines` + `mcp`.
- No `curl` / `wget` / `nc` / `ssh` / `scp` / `/dev/tcp` in any shell hook.
- No `http(s)://` URLs in executable code (only README badges/links and the OOXML XML
  namespace string, neither fetched).
- No `git push` / `git remote` / `git fetch` — local commits only.

**No install-time code execution.**
- `pyproject.toml` uses the stock setuptools backend with **no** custom build hooks and **no**
  `setup.py`. `pip install` runs no arbitrary code.

**Session data stays local.**
- `collect_data.py` prints JSON to **stdout** only.
- `generate_docx.py` writes a `.docx` to `~/Desktop/daily-report/` (or `--output`).
- `validate_docx.py` opens the `.docx` read-only.
- `ocean-dock`'s MCP server uses **stdio** by default (local pipes); the optional SSE mode
  binds to `127.0.0.1`. It is a listener, not an egress channel.

**The template `.docx` is inert.**
- No macros (`vbaProject`), no external/auto-fetch relationships (`TargetMode="External"`),
  no DDE/OLE/HYPERLINK field codes. It cannot phone home when opened.

## Non-exfiltration notes worth knowing (only relevant if you install ocean-dock's hooks)

These are **local** behaviors — nothing leaves the machine — but they're surprising. They
only fire if you wire ocean-dock's hooks into Claude Code (this report does **not**; it only
imports the read-only `session_store`):

1. **`hooks/stop.sh`** writes a digest of each finished session into the *working repo's*
   `.claude/LAST_HANDOFF.md`. If that repo is committed/pushed and `.claude/` isn't gitignored,
   session content (possibly including secrets) could leave via **your own** git remote.
2. **`hooks/cleanup_stop.sh`** auto-deletes build junk on session stop **and** unconditionally
   `rm -f` any top-level `test.py` / `tmp.py` / `debug.py` / `scratch.py` — a destructive
   surprise if you legitimately use those names.
3. **`switch.py`** stores Anthropic API keys in plaintext at `~/.claude/profiles.json`
   (local at-rest only; never transmitted).
4. The checked-in `.claude/settings.json` hardcodes the author's macOS paths
   (`/Users/ljn/...`), so on Windows those hooks are inert anyway.

## How this English port runs ocean-dock safely

To avoid pulling in ocean-dock's CLI/hooks/MCP entry points, the port does **not**
`pip install ocean-dock`. It puts `ocean-dock/src` on `PYTHONPATH` and imports only the
read-only `session_store`. A Windows-only upstream bug (`open()` without `encoding=`, which
fails on UTF-8 transcripts under the cp1252 default) is worked around with Python UTF-8 mode
(`PYTHONUTF8=1`) — no third-party code is modified.
