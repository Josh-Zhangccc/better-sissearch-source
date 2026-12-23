#!/usr/bin/env python3
"""Build compact AI-retrieval files from data/courses.json.

Outputs:
  data/index.json       - compact course index (code/title/subject/units/open/closed)
  data/instructors.json - instructor -> open-section course codes
  data/subjects/<S>.json - full course records for one subject

The full data/courses.json stays the site's data source; these files only make
it practical for a chat/agent to read a small slice instead of the whole
snapshot (about 1.6 MB).
"""
from __future__ import annotations

import collections
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
COURSES = os.path.join(DATA, "courses.json")
INDEX = os.path.join(DATA, "index.json")
INSTRUCTORS = os.path.join(DATA, "instructors.json")
SUBJECTS_DIR = os.path.join(DATA, "subjects")


def _dump(path: str, obj: object) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    data = json.load(open(COURSES, encoding="utf-8"))
    subjects = collections.defaultdict(list)
    for course in data["courses"]:
        subjects[course["subject"]].append(course)

    os.makedirs(SUBJECTS_DIR, exist_ok=True)
    for name in os.listdir(SUBJECTS_DIR):
        if name.endswith(".json"):
            os.remove(os.path.join(SUBJECTS_DIR, name))

    for subject, courses in sorted(subjects.items()):
        _dump(os.path.join(SUBJECTS_DIR, f"{subject}.json"), {
            "term": data["term"],
            "snapshot_date": data.get("snapshot_date"),
            "subject": subject,
            "courses": courses,
        })

    course_index = []
    instructors: dict[str, set[str]] = collections.defaultdict(set)
    for course in data["courses"]:
        open_count = sum(1 for s in course["sections"] if s.get("status") != "Closed")
        closed_count = sum(1 for s in course["sections"] if s.get("status") == "Closed")
        course_index.append([
            course["code"],
            course["title"],
            course["subject"],
            (course.get("detail") or {}).get("units"),
            open_count,
            closed_count,
        ])
        for section in course["sections"]:
            if section.get("status") == "Closed":
                continue
            instructors[section.get("instructor") or "Staff"].add(course["code"])

    _dump(INDEX, {
        "term": data["term"],
        "snapshot_date": data.get("snapshot_date"),
        "source": "sis-class-search",
        "count": len(data["courses"]),
        "fields": ["code", "title", "subject", "units", "open", "closed"],
        "note": "Compact index. Full records per subject: data/subjects/<SUBJECT>.json. "
                "Do not load data/courses.json into a chat.",
        "subjects": {
            subject: {"courses": len(courses),
                      "file": f"data/subjects/{subject}.json"}
            for subject, courses in sorted(subjects.items())
        },
        "courses": course_index,
    })

    _dump(INSTRUCTORS, {
        "term": data["term"],
        "snapshot_date": data.get("snapshot_date"),
        "note": "Instructor -> course codes, open sections only. 'Staff' means the "
                "instructor has not been published by SIS.",
        "instructors": {name: sorted(codes) for name, codes in sorted(instructors.items())},
    })

    print(f"wrote {INDEX} ({len(course_index)} courses)")
    print(f"wrote {INSTRUCTORS} ({len(instructors)} instructors)")
    print(f"wrote {len(subjects)} files under {SUBJECTS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
