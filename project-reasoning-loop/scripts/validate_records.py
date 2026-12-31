#!/usr/bin/env python3
"""Validate structured project lesson and global-candidate Markdown records."""

from __future__ import annotations

import argparse
from collections import Counter
import re
from pathlib import Path


HEADING_RE = re.compile(
    r"^##[ \t]+((?:LESSON|LES|GRC)-\d{8}-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*)(?=[ \t:：—–-]|$)(.*)$",
    re.MULTILINE,
)
STANDARD_RE = re.compile(r"^## ((?:LES|GRC)-\d{8}-\d{3}):", re.MULTILINE)
FIELD_RE = re.compile(r"^\*\*([^*\r\n]+):\*\*[ \t]*(.*)$", re.MULTILINE)
SECTION_RE = re.compile(r"^###[ \t]+(.+)$", re.MULTILINE)
LOOP_SECTION_RE = re.compile(r"^##[ \t]+(.+)$", re.MULTILINE)

REQUIRED = {
    "LES": {
        "fields": {"Scope", "Status", "Tags", "Date"},
        "sections": {
            "Observation",
            "Prior assumption",
            "Root cause",
            "Evidence",
            "Project guardrail",
            "Applicability",
            "Counterexample",
        },
    },
    "GRC": {
        "fields": {
            "Status",
            "Tags",
            "Date",
            "Origin-Projects",
            "Origin-Lessons",
        },
        "sections": {
            "Reasoning failure",
            "Proposed reasoning rule",
            "Evidence",
            "Applicability",
            "Counterexample",
            "Invalidation signal",
        },
    },
}

PROJECT_LOOP_FIELDS = {"Loop ID", "Status", "Global loop", "Updated"}
PROJECT_LOOP_SECTIONS = {
    "Identity and scope",
    "Authority map",
    "Inbound from global loop",
    "Execution and recovery",
    "Outbound to global loop",
    "Current phase and next checkpoint",
}
TASK_LANE_SECTION = "Task lanes and handoff"
TASK_LANE_MARKERS = {
    "Project/strategy lane",
    "Execution/run lane",
    "Project-to-execution",
    "Execution-to-project",
}


def record_text(text: str, *, keep_examples: bool = True) -> str:
    """Fenced examples are content, never record headings or authority fields."""
    lines = []
    marker = ""
    for line in text.splitlines():
        if marker:
            closing = line.lstrip(" ").rstrip()
            if len(line) - len(line.lstrip(" ")) <= 3 and closing.startswith(marker) and not closing.strip(marker[0]):
                marker = ""
            elif keep_examples and line.strip():
                lines.append("    " + line)
            continue
        opening = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if opening:
            marker = opening.group(1)
        else:
            lines.append(line)
    return "\n".join(lines)


def split_entries(text: str) -> list[tuple[str, str, str]]:
    headings = list(LOOP_SECTION_RE.finditer(text))
    entries: list[tuple[str, str, str]] = []
    for index, heading in enumerate(headings):
        match=HEADING_RE.match(heading.group())
        if match is None:
            continue
        end=headings[index+1].start() if index+1<len(headings) else len(text)
        title=match.group(2).lstrip(" \t:：—–-").strip()
        entries.append((match.group(1),title,text[heading.end():end]))
    return entries


def indexed_fields(text):
    pairs=[(k.strip(),v.strip()) for k,v in FIELD_RE.findall(text)]
    return dict(pairs), Counter(k for k,_ in pairs)


def indexed_sections(text, pattern):
    headings=list(pattern.finditer(text))
    pairs=[(h.group(1).strip(),text[h.end():headings[i+1].start() if i+1<len(headings) else len(text)].strip())
           for i,h in enumerate(headings)]
    return dict(pairs), Counter(k for k,_ in pairs)


def duplicate_authorities(fields, sections, field_names, section_names):
    return [f"duplicate {kind} {k}" for kind,counts,names in
            (("field",fields,field_names),("section",sections,section_names))
            for k in sorted(names) if counts[k]>1]


def validate_entry(entry_id: str, title: str, body: str, *, legacy_gaps: list[str] | None = None) -> list[str]:
    kind = entry_id[:3]
    spec = REQUIRED[kind]
    fields, field_counts = indexed_fields(body)
    sections, section_counts = indexed_sections(body, SECTION_RE)
    errors = [f"{entry_id}: {msg}" for msg in duplicate_authorities(
        field_counts,section_counts,spec["fields"],spec["sections"])]


    # A non-standard heading still has a boundary. Report missing schema
    # separately for old notes; explicit empty values and failed promotion
    # checks remain errors, independent of heading style.
    missing = errors if legacy_gaps is None else legacy_gaps
    if not title.strip():
        missing.append(f"{entry_id}: title is empty")
    for field in sorted(spec["fields"] - fields.keys()):
        missing.append(f"{entry_id}: missing field {field}")
    for field in sorted(spec["fields"] & fields.keys()):
        if not fields[field]:
            errors.append(f"{entry_id}: empty field {field}")
    for section in sorted(spec["sections"] - sections.keys()):
        missing.append(f"{entry_id}: missing section {section}")
    for section in sorted(spec["sections"] & sections.keys()):
        if not sections[section]:
            errors.append(f"{entry_id}: empty section {section}")

    if kind == "GRC" and fields.get("Status") in {"eligible", "approved"}:
        projects = [
            item.strip()
            for item in fields.get("Origin-Projects", "").split(",")
            if item.strip()
        ]
        if len(set(projects)) < 2:
            errors.append(
                f"{entry_id}: eligible/approved candidate needs at least two origin projects"
            )

    return errors


def validate_project_loop(path: Path, require_task_lanes: bool = False) -> list[str]:
    text = record_text(path.read_text(encoding="utf-8-sig"), keep_examples=False)
    fields, field_counts = indexed_fields(text)
    sections, section_counts = indexed_sections(text, LOOP_SECTION_RE)
    errors = [f"PROJECT_LOOP.md: {msg}" for msg in duplicate_authorities(
        field_counts,section_counts,PROJECT_LOOP_FIELDS,PROJECT_LOOP_SECTIONS|{TASK_LANE_SECTION})]
    for field in sorted(PROJECT_LOOP_FIELDS - fields.keys()):
        errors.append(f"PROJECT_LOOP.md: missing field {field}")
    for field in sorted(PROJECT_LOOP_FIELDS & fields.keys()):
        if not fields[field]:
            errors.append(f"PROJECT_LOOP.md: empty field {field}")
    for section in sorted(PROJECT_LOOP_SECTIONS - sections.keys()):
        errors.append(f"PROJECT_LOOP.md: missing section {section}")
    if fields.get("Status") not in {"active", "paused", "retired"}:
        errors.append("PROJECT_LOOP.md: Status must be active, paused, or retired")
    if fields.get("Global loop") != "project-reasoning-loop":
        errors.append("PROJECT_LOOP.md: Global loop must be project-reasoning-loop")
    if fields.get("Updated") == "YYYY-MM-DD":
        errors.append("PROJECT_LOOP.md: Updated is still a placeholder")
    if require_task_lanes and TASK_LANE_SECTION not in sections:
        errors.append(f"PROJECT_LOOP.md: missing section {TASK_LANE_SECTION}")
    if TASK_LANE_SECTION in sections:
        for marker in sorted(TASK_LANE_MARKERS):
            if marker not in sections[TASK_LANE_SECTION]:
                errors.append(f"PROJECT_LOOP.md: task-lane section missing marker {marker}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="Project root")
    parser.add_argument(
        "--require-project-loop",
        action="store_true",
        help="Require and validate PROJECT_LOOP.md",
    )
    parser.add_argument(
        "--require-task-lanes",
        action="store_true",
        help="Require the project/execution task-lane handoff contract",
    )
    args = parser.parse_args()

    base = Path(args.root).expanduser().resolve() / ".project-reasoning"
    files = [base / "LESSONS.md", base / "GLOBAL_CANDIDATES.md"]
    errors: list[str] = []
    record_count = 0
    partial: list[str] = []

    project_loop_path = base / "PROJECT_LOOP.md"
    if project_loop_path.exists():
        errors.extend(validate_project_loop(project_loop_path, args.require_task_lanes))
    elif args.require_project_loop or args.require_task_lanes:
        errors.append(f"missing file: {project_loop_path}")

    for path in files:
        if not path.exists():
            errors.append(f"missing file: {path}")
            continue
        text = record_text(path.read_text(encoding="utf-8-sig"))
        # A legacy heading still ends the previous record. Don't let missing
        # metadata in older project notes masquerade as a full validation.
        standard = set(STANDARD_RE.findall(text))
        legacy: list[str] = []
        seen: set[str] = set()
        for entry_id, title, body in split_entries(text):
            if entry_id in seen:
                errors.append(f"{path.name}: duplicate id {entry_id}")
            seen.add(entry_id)
            gaps = [] if entry_id not in standard else None
            errors.extend(validate_entry(entry_id, title, body, legacy_gaps=gaps))
            if gaps:
                legacy.append(entry_id)
            else:
                record_count += 1
        if legacy:
            preview = ", ".join(legacy[:3]) + (", ..." if len(legacy) > 3 else "")
            partial.append(f"{path.name}: {len(legacy)} unvalidated legacy record(s): {preview}")

    for notice in partial:
        print(f"Partial coverage: {notice}")
    if errors:
        print(f"Validation failed with {len(errors)} issue(s):")
        for error in errors:
            print(f"- {error}")
        return 1

    if partial:
        print(f"Validated only {record_count} structured record(s); coverage incomplete.")
        if not record_count:
            return 1
    else:
        print(f"Validation passed: {record_count} structured record(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
