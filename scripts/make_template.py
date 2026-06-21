#!/usr/bin/env python3
"""Generate the English daily-report template (templates/template.docx).

The template is built to satisfy validate_docx.py exactly:
- A4 page (11906 x 16838 twip)
- Margins: left/right 1800 twip, top/bottom 1440 twip
- Heading 1 style: 22pt bold
- Heading 2 style: 16pt bold
- Sections: "Today's Work", "Support Needed", "Tomorrow's Plan"
- Placeholders: {{work_items}}, {{support}}, {{plan_items}}

Run once to (re)create the template:
    python make_template.py
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn

_OUT = Path(__file__).resolve().parent.parent / "templates" / "template.docx"

# Exact twip values validate_docx.py checks for.
_PG = {"w": "11906", "h": "16838"}
_MAR = {"left": "1800", "right": "1800", "top": "1440", "bottom": "1440",
        "header": "720", "footer": "720", "gutter": "0"}


def _force_section_dims(doc) -> None:
    """Write exact pgSz / pgMar twip integers directly onto the body sectPr.

    Setting raw integers avoids any unit-conversion rounding so the values match
    validate_docx.py byte-for-byte.
    """
    sect_pr = doc.element.body.find(qn("w:sectPr"))
    if sect_pr is None:
        return

    pg_sz = sect_pr.find(qn("w:pgSz"))
    if pg_sz is None:
        from docx.oxml import OxmlElement
        pg_sz = OxmlElement("w:pgSz")
        sect_pr.append(pg_sz)
    pg_sz.set(qn("w:w"), _PG["w"])
    pg_sz.set(qn("w:h"), _PG["h"])

    pg_mar = sect_pr.find(qn("w:pgMar"))
    if pg_mar is None:
        from docx.oxml import OxmlElement
        pg_mar = OxmlElement("w:pgMar")
        sect_pr.append(pg_mar)
    for k, v in _MAR.items():
        pg_mar.set(qn(f"w:{k}"), v)


def build() -> str:
    doc = Document()

    # Heading style definitions (validate_docx.py reads these from the style defs)
    h1 = doc.styles["Heading 1"].font
    h1.size = Pt(22)
    h1.bold = True
    h2 = doc.styles["Heading 2"].font
    h2.size = Pt(16)
    h2.bold = True

    # Document title (uses Heading 1)
    doc.add_heading("Daily Report", level=1)
    doc.add_paragraph("")

    # Section 1: Today's Work
    doc.add_heading("Today's Work", level=2)
    doc.add_paragraph("{{work_items}}")
    doc.add_paragraph("")

    # Section 2: Support Needed
    doc.add_heading("Support Needed", level=2)
    doc.add_paragraph("{{support}}")
    doc.add_paragraph("")

    # Section 3: Tomorrow's Plan
    doc.add_heading("Tomorrow's Plan", level=2)
    doc.add_paragraph("{{plan_items}}")

    _force_section_dims(doc)

    # Neutral document metadata (avoid leaking the generating machine's user)
    cp = doc.core_properties
    cp.author = "claude-daily-report"
    cp.last_modified_by = "claude-daily-report"
    cp.comments = "Daily report template"

    _OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(_OUT))
    return str(_OUT)


if __name__ == "__main__":
    path = build()
    print(f"Template written: {path}")
