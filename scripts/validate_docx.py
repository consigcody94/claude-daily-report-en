#!/usr/bin/env python3
"""Validate that a generated daily-report .docx matches the template spec.

Checks:
- Page size: A4 (21.0 x 29.7 cm)
- Margins: left/right 3.2cm, top/bottom 2.5cm
- Heading 1: 22pt bold
- Heading 2: 16pt bold
- Must contain three sections: Today's Work, Support Needed, Tomorrow's Plan
- Today's Work >= 5 lines (work items, excluding headings and project names)
- Tomorrow's Plan >= 3 lines

Usage:
    python validate_docx.py <docx_path>
    # exit code 0 = pass, 1 = fail
"""

from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

# Section headings expected in the English template
SECTIONS = ("Today's Work", "Support Needed", "Tomorrow's Plan")

# Template standard values (raw XML twip units, to avoid python-docx conversion issues)
_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
_EXPECTED = {
    "pg_w": 11906,    # 21.0cm in twip
    "pg_h": 16838,    # 29.7cm in twip
    "m_left": 1800,   # 3.2cm in twip
    "m_right": 1800,  # 3.2cm in twip
    "m_top": 1440,    # 2.5cm in twip
    "m_bottom": 1440, # 2.5cm in twip
    "h1_size": 279400,  # 22pt in EMU (python-docx font.size uses EMU)
    "h2_size": 203200,  # 16pt in EMU
}


def _read_sect_pr_twip(docx_path: str) -> dict:
    """Read the body sectPr twip values directly from the docx zip."""
    with zipfile.ZipFile(docx_path) as z:
        with z.open("word/document.xml") as f:
            tree = ET.parse(f)
    body = tree.find(".//w:body", _NS)
    sect_pr = body.find("w:sectPr", _NS)
    if sect_pr is None:
        return {}
    pg_sz = sect_pr.find("w:pgSz", _NS)
    pg_mar = sect_pr.find("w:pgMar", _NS)
    result = {}
    if pg_sz is not None:
        result["pg_w"] = int(pg_sz.get(f"{{{_NS['w']}}}w", "0"))
        result["pg_h"] = int(pg_sz.get(f"{{{_NS['w']}}}h", "0"))
    if pg_mar is not None:
        for attr in ("left", "right", "top", "bottom"):
            result[f"m_{attr}"] = int(pg_mar.get(f"{{{_NS['w']}}}{attr}", "0"))
    return result


def validate(docx_path: str) -> list[str]:
    """Validate the docx format; return a list of errors. Empty = all passed."""
    errors: list[str] = []

    if not Path(docx_path).exists():
        return [f"File not found: {docx_path}"]

    # Page setup: read twip values directly from XML
    sect = _read_sect_pr_twip(docx_path)
    if not sect:
        errors.append("Page setup (sectPr) not found")

    page_checks = [
        ("Page width", "pg_w", _EXPECTED["pg_w"]),
        ("Page height", "pg_h", _EXPECTED["pg_h"]),
        ("Left margin", "m_left", _EXPECTED["m_left"]),
        ("Right margin", "m_right", _EXPECTED["m_right"]),
        ("Top margin", "m_top", _EXPECTED["m_top"]),
        ("Bottom margin", "m_bottom", _EXPECTED["m_bottom"]),
    ]
    for name, key, expected in page_checks:
        actual = sect.get(key)
        if actual is None or actual != expected:
            errors.append(f"{name} mismatch: actual {actual} twip != expected {expected} twip")

    # Style checks: need python-docx to read style definitions
    from docx import Document
    doc = Document(docx_path)
    h1_font = doc.styles["Heading 1"].font
    h2_font = doc.styles["Heading 2"].font

    if h1_font.size != _EXPECTED["h1_size"]:
        errors.append(f"Heading 1 size mismatch: {h1_font.size} != {_EXPECTED['h1_size']}")
    if not h1_font.bold:
        errors.append("Heading 1 is not bold")

    if h2_font.size != _EXPECTED["h2_size"]:
        errors.append(f"Heading 2 size mismatch: {h2_font.size} != {_EXPECTED['h2_size']}")
    if not h2_font.bold:
        errors.append("Heading 2 is not bold")

    # Section completeness
    texts = [p.text.strip() for p in doc.paragraphs]
    for section in SECTIONS:
        if section not in texts:
            errors.append(f"Missing section: {section}")

    # Line-count checks
    if SECTIONS[0] in texts and SECTIONS[1] in texts:
        work_start = texts.index(SECTIONS[0]) + 1
        work_end = texts.index(SECTIONS[1])
        # Only count work items starting with "(number)", excluding project-name lines
        work_items = [t for t in texts[work_start:work_end] if re.match(r"^\(\d+\)", t.strip())]
        if len(work_items) < 5:
            errors.append(f"Today's Work has only {len(work_items)} lines, requires >= 5")

    if SECTIONS[2] in texts:
        plan_start = texts.index(SECTIONS[2]) + 1
        plan_items = [t for t in texts[plan_start:] if t]
        if len(plan_items) < 3:
            errors.append(f"Tomorrow's Plan has only {len(plan_items)} lines, requires >= 3")

    return errors


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python validate_docx.py <docx_path>")
        sys.exit(1)

    errors = validate(sys.argv[1])
    if errors:
        print("Format validation FAILED:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    else:
        print("Format validation passed")
        sys.exit(0)


if __name__ == "__main__":
    main()
