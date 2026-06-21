#!/usr/bin/env python3
"""Generate a .docx daily report from collected work data and a template.

The template uses {{placeholders}} that this script replaces.

Template placeholders:
  {{work_items}}  - today's work items (already numbered)
  {{support}}     - support needed
  {{plan_items}}  - tomorrow's plan

Usage:
    python generate_docx.py <data.json> [--output <path>] [--template <path>]
"""

from __future__ import annotations

import json
import copy
import re
import shutil
import sys
from datetime import date
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# Default output directory for reports
_DEFAULT_OUTPUT_DIR = Path.home() / "Desktop" / "daily-report"
# Default template path
_DEFAULT_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "template.docx"


def generate_docx(data: dict, output_path: str | None = None,
                  template_path: str | None = None) -> str:
    """Generate the daily-report .docx file.

    Args:
        data: structured data produced by collect_data.py
        output_path: output path, default ~/Desktop/daily-report/daily_report_MMDD.docx
        template_path: template file path, default uses the built-in template

    Returns:
        The path of the generated file.
    """
    tmpl = template_path or str(_DEFAULT_TEMPLATE)
    if not Path(tmpl).exists():
        raise FileNotFoundError(f"Template not found: {tmpl}")

    # Build replacement content
    work_items = _build_work_items(data)
    plan_items = _build_plan_items(data)
    support = "None"

    # Copy the template, then edit the copy
    if output_path is None:
        _DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        output_path = str(_DEFAULT_OUTPUT_DIR / f"daily_report_{date.today().strftime('%m%d')}.docx")

    shutil.copy2(tmpl, output_path)
    doc = Document(output_path)

    # Replace template variables; split on \n into separate paragraphs
    replacements = {
        "{{work_items}}": work_items,
        "{{support}}": support,
        "{{plan_items}}": plan_items,
    }

    body = doc.element.body
    all_p = list(body.findall(qn("w:p")))

    for p_elem in all_p:
        # Get the paragraph text (merge all runs)
        runs = p_elem.findall(".//" + qn("w:r"))
        full_text = ""
        for r in runs:
            t = r.find(qn("w:t"))
            if t is not None and t.text:
                full_text += t.text

        # Check whether it contains a template variable
        matched_var = None
        for var_name, var_value in replacements.items():
            if var_name in full_text:
                matched_var = (var_name, var_value)
                break

        if matched_var is None:
            continue

        var_name, var_value = matched_var
        lines = var_value.split("\n")

        # Fully replace the paragraph content
        # First clear the existing runs
        for r in runs:
            t = r.find(qn("w:t"))
            if t is not None:
                t.text = ""

        # Write the first line into the first run (only the first line if multi-line)
        if runs:
            first_line = lines[0] if lines else ""
            # Handle the <<BOLD>> marker
            if first_line.startswith("<<BOLD>>"):
                first_line = first_line[len("<<BOLD>>"):]
                rPr = runs[0].find(qn("w:rPr"))
                if rPr is None:
                    rPr = OxmlElement("w:rPr")
                    runs[0].insert(0, rPr)
                b_elem = OxmlElement("w:b")
                rPr.append(b_elem)
            first_t = runs[0].find(qn("w:t"))
            if first_t is not None:
                first_t.text = first_line

        # Clear subsequent runs (if any)
        for i in range(1, len(runs)):
            t = runs[i].find(qn("w:t"))
            if t is not None:
                t.text = ""

        # Create new paragraphs for remaining lines (insert in reverse,
        # because addnext always lands directly after p_elem)
        if len(lines) > 1:
            ref_pPr = None
            pPr = p_elem.find(qn("w:pPr"))
            if pPr is not None:
                ref_pPr = copy.deepcopy(pPr)

            # Reverse-order insert so final order matches `lines`
            for line in reversed(lines[1:]):
                new_p = OxmlElement("w:p")
                if ref_pPr is not None:
                    new_p.append(copy.deepcopy(ref_pPr))
                new_r = OxmlElement("w:r")
                # Check the <<BOLD>> marker and set bold
                is_bold = line.startswith("<<BOLD>>")
                if is_bold:
                    line = line[len("<<BOLD>>"):]
                    rPr = OxmlElement("w:rPr")
                    b_elem = OxmlElement("w:b")
                    rPr.append(b_elem)
                    new_r.append(rPr)
                new_t = OxmlElement("w:t")
                new_t.text = line
                new_t.set(qn("xml:space"), "preserve")
                new_r.append(new_t)
                new_p.append(new_r)
                # Insert after the current paragraph
                p_elem.addnext(new_p)

    doc.save(output_path)
    return output_path


def _strip_existing_number(text: str) -> str:
    """Strip a leading number from main_task to avoid double numbering."""
    return re.sub(r"^\s*[\(（]?\d+[）)]\s*", "", text)


def _build_work_items(data: dict) -> str:
    """Build today's work items, numbered.

    Project names are prefixed with <<BOLD>> so they render as bold paragraphs.
    """
    lines: list[str] = []
    for proj_name, proj_data in data["projects"].items():
        lines.append(f"<<BOLD>>{proj_name}")
        # Collect all valid work items
        work_items = []
        for session in proj_data["sessions"]:
            text = session.get("main_task", "")
            if not text:
                continue
            text = _strip_existing_number(text)
            if not text:
                continue
            if len(text) > 200:
                text = text[:197] + "..."
            work_items.append(text)
        # Append metrics
        if proj_data.get("all_metrics"):
            metrics_text = ", ".join(proj_data["all_metrics"])
            work_items.append(metrics_text)
        # Number them from 1, contiguous, in order of completion
        for idx in range(len(work_items)):
            item = work_items[idx]
            lines.append(f"({idx + 1}) {item}")
    return "\n".join(lines)


def _build_plan_items(data: dict) -> str:
    """Build tomorrow's plan, ensuring at least 3 items."""
    suggestions: list[str] = []
    seen: set[str] = set()

    def _add(text: str) -> None:
        """Add with dedupe."""
        if text not in seen:
            seen.add(text)
            suggestions.append(text)

    # Prefer an explicit tomorrow_plan from the JSON
    if "tomorrow_plan" in data and data["tomorrow_plan"]:
        for item in data["tomorrow_plan"]:
            _add(item)
        if len(suggestions) >= 3:
            return "\n".join(suggestions[:7])

    for proj_name, proj_data in data["projects"].items():
        # Source 1: unresolved issues
        for issue in proj_data.get("all_issues", [])[:2]:
            _add(f"[{proj_name}] Investigate and fix: {issue[:60]}")

        # Source 2: unfinished todos
        for session in proj_data["sessions"]:
            progress = session.get("todo_progress", "")
            if "Completed" in progress:
                nums = re.findall(r"\d+", progress)
                if len(nums) == 2 and nums[0] != nums[1]:
                    _add(f"[{proj_name}] Continue unfinished tasks ({progress})")

        # Source 3: key decisions / follow-ups mentioned in the session
        for session in proj_data["sessions"]:
            for decision in session.get("decisions", [])[:1]:
                if len(decision) > 10:
                    _add(f"[{proj_name}] Follow up: {decision[:60]}")

        # Source 4: outstanding errors
        for error in proj_data.get("all_errors", [])[:1]:
            if len(error) > 10:
                _add(f"[{proj_name}] Resolve outstanding issue: {error[:60]}")

    # Fallback: generic plan items based on project name, ensure at least 3
    while len(suggestions) < 3:
        for proj_name in data["projects"]:
            fallbacks = [
                f"[{proj_name}] Feature iteration and refinement",
                f"[{proj_name}] Improve code quality and test coverage",
                f"[{proj_name}] Performance optimization and stability",
            ]
            for fb in fallbacks:
                if len(suggestions) >= 3:
                    break
                _add(fb)
            if len(suggestions) >= 3:
                break
        # Safety: if there are no projects at all, avoid an infinite loop
        if not data["projects"]:
            break

    return "\n".join(suggestions[:5])


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python generate_docx.py <data.json> [--output <path>] [--template <path>]")
        sys.exit(1)

    data_path = sys.argv[1]
    output_path = None
    template_path = None

    if "--output" in sys.argv:
        idx = sys.argv.index("--output")
        if idx + 1 < len(sys.argv):
            output_path = sys.argv[idx + 1]

    if "--template" in sys.argv:
        idx = sys.argv.index("--template")
        if idx + 1 < len(sys.argv):
            template_path = sys.argv[idx + 1]

    with open(data_path, encoding="utf-8") as f:
        data = json.load(f)

    path = generate_docx(data, output_path, template_path)
    print(f"Daily report generated: {path}")


if __name__ == "__main__":
    main()
