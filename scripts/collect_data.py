#!/usr/bin/env python3
"""Collect today's work data from ocean-dock, filter by project, output structured JSON.

Usage:
    python collect_data.py [project1] [project2] ...
    python collect_data.py                      # all projects today
    python collect_data.py airQA skill_engine   # only these two projects
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime

from ocean_dock.session_store import (
    extract_work_summary,
    list_all_sessions,
)

# Quantitative-metric patterns (English). Matched case-insensitively.
_METRIC_PATTERNS: list[str] = [
    # "40% accuracy", "12% improvement", "35% reduction", "20% faster"
    r'\d+(?:\.\d+)?%\s*(?:accuracy|precision|recall|improvement|increase|gain|'
    r'decrease|reduction|drop|faster|slower|higher|lower|coverage)',
    # "accuracy from 80% to 95%", "hit rate 80% -> 95%"
    r'(?:accuracy|hit rate|recall|precision|coverage|throughput)\s*'
    r'(?:improved\s*)?(?:from|by)?\s*\d+(?:\.\d+)?%\s*(?:to|->|→|vs\.?)\s*\d+(?:\.\d+)?%',
    # "92% vs 80%"
    r'\d+(?:\.\d+)?%\s*(?:vs\.?|versus)\s*\d+(?:\.\d+)?%',
    # "reduced latency by 40%", "improved performance by 30%"
    r'(?:reduced|decreased|cut|lowered|shortened|improved|increased|boosted|'
    r'sped up|optimi[sz]ed)\s+(?:[\w\s]{0,30}?)\s*(?:by\s*)?\d+(?:\.\d+)?%',
    # "reduced by 35%", "increased 2x"
    r'(?:reduced|decreased|cut|saved|improved|increased|boosted)\s+(?:by\s*)?'
    r'\d+(?:\.\d+)?\s*(?:%|x|times)',
    # "fixed 5 bugs", "resolved 3 issues", "closed 7 tickets"
    r'(?:fixed|resolved|closed|handled|addressed)\s+\d+\s+'
    r'(?:bugs?|issues?|tickets?|tests?|errors?|items?|cases?)',
    # "120ms latency", "2s response time" — a perf keyword must be adjacent so we
    # do not match bare "<n> s" durations (which are usually not metrics)
    r'(?:latency|response time|response|build time|runtime|load time)\s*[:=]?\s*'
    r'\d+(?:\.\d+)?\s*(?:ms|s|sec|secs|seconds?|min|mins|minutes?)\b',
    r'\d+(?:\.\d+)?\s*(?:ms|sec|secs|seconds?|minutes?)\s+'
    r'(?:latency|response|build|runtime|load time)\b',
]

_METRIC_RE = [re.compile(p, re.IGNORECASE) for p in _METRIC_PATTERNS]


def _get_today() -> date:
    return datetime.now().date()


def _is_today_session(session) -> bool:
    """Return True if the session was last active today."""
    last_at = getattr(session, "_last_at", session.started_at)
    if last_at is None:
        return False
    return last_at.date() == _get_today()


def _has_substantive_work(summary: dict) -> bool:
    """Return True if the session has real work (filters out empty/aborted sessions)."""
    real_requests = [r for r in summary["user_requests"] if len(r) > 5]
    return len(real_requests) >= 1


def _extract_project_name(cwd: str) -> str:
    """Derive a short project name from the working directory (last path segment)."""
    from pathlib import Path
    parts = Path(cwd).parts
    return parts[-1] if parts else cwd


def _extract_metrics(all_text: str) -> list[str]:
    """Extract quantitative metrics from text."""
    metrics: list[str] = []
    for rx in _METRIC_RE:
        metrics.extend(m.strip() for m in rx.findall(all_text))
    # Dedupe while preserving order, cap at 5
    return list(dict.fromkeys(metrics))[:5]


def _summarize_session(session, summary: dict) -> dict:
    """Distill a session into a daily-report entry."""
    requests = summary["user_requests"]
    decisions = summary["decisions"]
    assistant_texts = summary["assistant_summaries"]

    # Main task description: first meaningful user request
    main_task = ""
    for req in requests:
        if len(req) > 10:
            main_task = req[:200]
            break
    if not main_task and assistant_texts:
        main_task = assistant_texts[0][:200]

    # Quantitative metrics
    all_text = " ".join(requests + decisions + assistant_texts)
    metrics = _extract_metrics(all_text)

    # Todo progress
    todo_progress = ""
    if summary["todo_snapshots"]:
        last_snapshot = summary["todo_snapshots"][-1]
        completed = last_snapshot.count("[x]")
        total = last_snapshot.count("[") - completed
        if completed > 0:
            todo_progress = f"Completed {completed}/{completed + total} tasks"

    return {
        "session_id": session.session_id[:8],
        "main_task": main_task,
        "metrics": metrics,
        "decisions": [d[:150] for d in decisions[:3] if len(d) > 15],
        "todo_progress": todo_progress,
        "issues": summary["errors_or_issues"][:3],
        "file_changes": len(summary["files_modified"]) + len(summary["files_created"]),
        "request_count": len(requests),
    }


def collect(project_filters: list[str] | None = None) -> dict:
    """Collect today's work data.

    Args:
        project_filters: list of project names to filter by (fuzzy match). None = all.

    Returns:
        Structured data dict with projects, total_sessions, filtered_sessions.
    """
    all_sessions = list_all_sessions()
    today_sessions = [s for s in all_sessions if _is_today_session(s)]

    # Group by project
    projects: dict[str, list] = {}
    for session in today_sessions:
        proj_name = _extract_project_name(session.cwd)

        if project_filters:
            matched = any(
                f.lower() in proj_name.lower() or f.lower() in session.cwd.lower()
                for f in project_filters
            )
            if not matched:
                continue

        projects.setdefault(proj_name, []).append(session)

    result = {
        "date": _get_today().isoformat(),
        "projects": {},
        "total_sessions": len(today_sessions),
        "filtered_sessions": sum(len(v) for v in projects.values()),
    }

    for proj_name, sessions in projects.items():
        proj_data: dict = {"sessions": [], "work_items": [], "all_metrics": [], "all_issues": []}

        for session in sessions:
            summary = extract_work_summary(session.jsonl_path, session.cwd)
            if not _has_substantive_work(summary):
                continue

            item = _summarize_session(session, summary)
            proj_data["sessions"].append(item)
            proj_data["work_items"].append(item["main_task"])
            proj_data["all_metrics"].extend(item["metrics"])
            proj_data["all_issues"].extend(item["issues"])

        # Dedupe
        proj_data["all_metrics"] = list(dict.fromkeys(proj_data["all_metrics"]))[:10]
        proj_data["all_issues"] = list(dict.fromkeys(proj_data["all_issues"]))[:5]

        if proj_data["sessions"]:
            result["projects"][proj_name] = proj_data

    return result


def main() -> None:
    project_filters = sys.argv[1:] if len(sys.argv) > 1 else None
    data = collect(project_filters)
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
