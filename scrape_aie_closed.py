#!/usr/bin/env python3
"""Add closed sections for the two AI-exploration courses.

The regular Class Search snapshot contains open classes only. AIE 1902 /
AIE 1904 are college-run exploration courses whose full section list is
published by SAI, and a section can be closed while still being useful for
planning. This script queries SIS Class Search with the open-only filter
switched off for those two courses, adds any section missing from the open
snapshot with ``"status": "Closed"``, and leaves every other course alone.
Run ``apply_sai.py`` afterwards to overlay the SAI times and instructors.

Read-only: Class Search queries only.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sissearch as ss  # noqa: E402

COURSES = os.path.join(HERE, "data", "courses.json")
TARGETS = [("AIE", "1902"), ("AIE", "1904")]


def merge_closed(data: dict, subject: str, catalog: str, finder) -> list[dict]:
    """Fetch all-seats rows for one course and append missing sections."""
    code = f"{subject} {catalog}"
    course = next((c for c in data["courses"] if c["code"] == code), None)
    if course is None:
        return []

    d = finder.search(subject, catalog, extra={ss.OPEN: "N"})
    d["courses"] = finder.expand(d.get("courses", []), d)
    normalised, _ = ss.normalise([
        {"course": row["course"], "sections": list(row.get("sections") or [])}
        for row in d.get("courses", [])
    ])
    entry = normalised.get(code)
    if not entry:
        return []

    have = {s["class_number"] for s in course["sections"]}
    added: list[dict] = []
    for section in entry["sections"]:
        if section["class_number"] in have:
            continue
        section["status"] = "Closed"
        course["sections"].append(section)
        added.append({"section": section["section"],
                      "class_number": section["class_number"]})
    if added:
        course["sections"].sort(key=lambda s: s["class_number"])
    return added


def main() -> int:
    data = json.load(open(COURSES, encoding="utf-8"))
    finder = ss.Finder()
    total = 0
    for subject, catalog in TARGETS:
        finder.ensure_form()
        code = f"{subject} {catalog}"
        try:
            added = merge_closed(data, subject, catalog, finder)
        except Exception as exc:  # keep the failure visible, write nothing
            print(f"ERROR {code}: {type(exc).__name__}: {exc}", flush=True)
            return 1
        total += len(added)
        print(f"{code}: added {len(added)} closed section(s): {added}", flush=True)

    if total:
        with open(COURSES, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        sections = sum(len(c["sections"]) for c in data["courses"])
        print(f"wrote {COURSES}; sections={sections}")
    else:
        print("no sections added")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
