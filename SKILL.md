---
description: Generate a work daily report that summarizes everything done today across all Claude Code sessions, oriented toward outcomes and value. Triggers when the user says "daily report", "what did I do today", "work summary", "standup", "daily-report", or "write my daily report". Also supports filtering by project name, e.g. "daily report project_a project_b" summarizes only those two projects.
---

# Daily Report Generator (outcome-oriented)

Generate an **outcome- and value-oriented** work daily report (.docx) from all of today's
Claude Code session records.

## Core principles

- **Say what you did, not which files you touched**: a daily report is for people, not a git log
- **Include metrics when they exist**: accuracy, latency, counts are the best proof of value, but never invent them
- **Natural and honest**: use normal working language, avoid empty buzzwords
- **Light framing is fine**: "fixed a bug" can become "improved the stability of module X", but don't over-sell
- **Skip process detail**: don't write the investigation steps, only the results
- File changes should not appear in the body
- Never fabricate metrics that are not in the data

## Steps

### Step 1: Run the data-collection script

The script reads today's session data from ocean-dock, filters by project, and outputs structured JSON.

```bash
python3 <skill_dir>/scripts/collect_data.py [project1] [project2] ...
```

- If the user specifies project names (e.g. `/daily-report project_a project_b`), only collect those projects' sessions
- If no project name is given, collect all of today's sessions
- Save the output to a temp file (e.g. `daily_report_data.json`)

### Step 2: Polish the work descriptions

Read the collected JSON and polish each project's `main_task`:

1. **De-noise**: remove `@file/paths`, code snippets, command-line output, and other non-human-readable content
2. **Functionalize**: rewrite "modified file X" as "implemented feature X"
3. **Add metrics**: if the session has `metrics`, weave them in naturally
4. **Light framing**: describe the work in normal professional terms, neither over-selling nor under-selling
5. **Merge duplicates**: if several sessions of the same project did the same thing, merge into one line
6. **Keep it short**: one sentence per work item

Update the `main_task` fields in the JSON, leaving other fields unchanged.

### Step 3: Generate the .docx

```bash
python3 <skill_dir>/scripts/generate_docx.py <data.json>
```

The script writes `daily_report_MMDD.docx` to `~/Desktop/daily-report/`.

### Step 4: Output a preview

After generating, read the .docx content and output it to the user verbatim as a preview.

**Notes**:
- **Do not format it yourself**: output the actual content read from the .docx
- **Do not add numbers**: the script already added `(1)(2)(3)...`, don't double them up
- **Do not rewrite content**: output exactly what the .docx says
- **Project-name lines have no number**: output the project name as-is, no `(1)` prefix
- If Tomorrow's Plan has fewer than 3 items, do not output the preview; go back to step 2/3 and regenerate

## Content rules (hard requirements)

- **Today's Work must have at least 5 lines**: if the script collected fewer than 5 valid work items, backfill from `decisions`, `assistant_summaries`, and `bash_commands`. Split finer rather than leave it short
- **Tomorrow's Plan must have at least 3 lines**: derive from leftover issues, unfinished tasks, errors/issues, and todo progress. May include: bug fixes, performance work, feature iterations, technical investigations
- **Support Needed defaults to "None"**: unless the user explicitly states an external dependency or resource need, write "None"; do not infer it from errors/issues

## Output format

- Each project name on its own line, bold
- Each work item on one line: `(n) {what you did}, {effect/metric}`
- Include a metric if there is one; otherwise state clearly what was done / what problem was solved
- Merge duplicates: multiple iterations of one feature become one line
- Concise and direct: one sentence per work item, no stream-of-consciousness
- Skip any session with no substantive work
- Never fabricate metrics that are not in the data
- Natural working language: read like a normal engineer's report, not marketing copy
