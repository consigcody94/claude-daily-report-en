<div align="center">

# claude-daily-report (English)

**AI-powered work daily-report generator** — automatically distills work highlights from your Claude Code session records and produces a polished .docx daily report in one step.

</div>

> English port of [ArtLjn/claude-daily-report](https://github.com/ArtLjn/claude-daily-report).
> All prompts, comments, metric detection, the document template, and the output are in English.

---

## What does it do?

You use Claude Code every day, but at end of day you don't feel like writing a daily report? This Skill automatically reads all of today's session records, intelligently distills the work, and generates a well-formatted, substantive Word daily report.

**Key features:**

- **Auto collection** — extracts today's work data from Claude Code session records, grouped by project
- **Smart polishing** — rewrites "modified file X" into "implemented feature X" in natural professional language
- **Metrics extraction** — automatically detects quantitative metrics mentioned in sessions (accuracy, performance gains, latency, counts, etc.) using **English** patterns
- **Project filtering** — filter by project name to summarize only the projects you care about
- **Template output** — generates a formatted report from a .docx template (A4 + custom styles)
- **Format validation** — a built-in validator ensures the report meets minimum line and section requirements

## Example output

```
Today's Work

acme-api
(1) Refactored the auth module to support JWT + refresh-token rotation
(2) Fixed order-list pagination, cut p95 response time by 40%

web-dashboard
(1) Built the reports export view with CSV download
(2) Reduced initial bundle size 35% via code-splitting

Support Needed
None

Tomorrow's Plan
(1) Investigate the intermittent re-login session drop
(2) Add unit tests for the token-refresh path
(3) Follow up on the caching-strategy decision
```

> Work items are numbered per project (each project restarts at `(1)`). All names above
> are illustrative placeholders.

## Quick start

### Prerequisites

- Python 3.10+
- [ocean-dock](https://github.com/ArtLjn/ocean-dock) — Claude Code session manager (provides `ocean_dock.session_store`)
- [python-docx](https://github.com/python-openxml/python-docx) — Word document generation

### Install

```bash
# Clone into your Claude Code skills directory
git clone https://github.com/consigcody94/claude-daily-report-en.git ~/.claude/skills/daily-report-en

# Install Python dependencies
pip install python-docx ocean-dock
```

> The template is generated, not shipped as an opaque binary. To (re)build it:
> ```bash
> python3 scripts/make_template.py
> ```

### Usage

In Claude Code:

```
/daily-report-en              # report for all of today's projects
/daily-report-en my_project   # only specific project(s)
```

Or run the scripts manually:

```bash
# Step 1: collect data
python3 scripts/collect_data.py > daily_report_data.json

# Step 2: generate the .docx
python3 scripts/generate_docx.py daily_report_data.json

# Step 3 (optional): validate the format
python3 scripts/validate_docx.py ~/Desktop/daily-report/daily_report_MMDD.docx
```

The template is generated, not shipped as an opaque binary. To (re)build it:

```bash
python3 scripts/make_template.py
```

## Windows note

The upstream `ocean-dock` reader opens transcript files without specifying an encoding, so on
Windows (default code page `cp1252`) it can crash on UTF-8 session logs with a
`UnicodeDecodeError`. Run Python in UTF-8 mode to avoid it — no code changes required:

```powershell
# PowerShell
$env:PYTHONUTF8 = "1"
python scripts\collect_data.py > daily_report_data.json
```

```bash
# bash / Git Bash
PYTHONUTF8=1 python3 scripts/collect_data.py > daily_report_data.json
```

If you prefer not to install `ocean-dock` as a package (which also adds its CLI and optional
hooks), you can point Python at its source instead and import only the read-only reader:

```bash
PYTHONPATH=/path/to/ocean-dock/src PYTHONUTF8=1 python3 scripts/collect_data.py
```

## Project structure

```
claude-daily-report-en/
├── SKILL.md                 # Skill definition (entry point for Claude Code)
├── scripts/
│   ├── collect_data.py      # Data collection from session records (English metric patterns)
│   ├── generate_docx.py     # Document generation (structured data -> Word)
│   ├── validate_docx.py     # Format validation (English sections)
│   └── make_template.py     # Builds templates/template.docx (reproducible)
├── templates/
│   └── template.docx        # English Word template
├── AUDIT.md                 # Security audit (no data exfiltration / phone-home)
├── README.md
└── LICENSE
```

## Customization

**Template** — edit `templates/template.docx` (or `scripts/make_template.py`) with these placeholders:

| Placeholder | Description |
|-------------|-------------|
| `{{work_items}}` | Today's work items (auto-numbered) |
| `{{support}}` | Support needed |
| `{{plan_items}}` | Tomorrow's plan |

**Output path** — defaults to `~/Desktop/daily-report/`, customizable via `--output`:

```bash
python3 scripts/generate_docx.py data.json --output /path/to/output.docx
```

## Privacy / data handling

This tool runs **entirely locally**. It reads your Claude Code session transcripts from
`~/.claude/projects/` and writes a `.docx` to `~/Desktop/daily-report/`. It performs **no
network access** — nothing is uploaded, posted, or sent anywhere. See [AUDIT.md](AUDIT.md)
for a full security review of this skill and its upstream `ocean-dock` dependency.

## License

MIT License — see [LICENSE](LICENSE).
