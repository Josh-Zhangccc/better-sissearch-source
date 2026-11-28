#!/usr/bin/env python3
"""One-shot SIS Class Search scraper -> static course DB for BetterSISSearch.

Runtime of the web app never touches SIS: this runs offline (a few minutes)
and writes data/courses.json, which the frontend loads as a static file.

SIS refuses a class search that matches more than 50 classes, so an oversized
subject is bucketed with the catalog-number `greater than or equal to` match
(`--match greater`) and bisected until every query is under the ceiling.

Usage:
  python scrape.py                 # all subjects (resumable, per-subject cache)
  python scrape.py --subject MAT   # one subject, for testing
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

from siscli.api import Sis

TERM = "2026-27 Term 2"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
os.makedirs(DATA, exist_ok=True)
SUBJECTS_FILE = os.path.join(DATA, "subjects.json")
COURSES_FILE = os.path.join(DATA, "courses.json")
PARTS = os.path.join(DATA, "parts")
os.makedirs(PARTS, exist_ok=True)

_OVERFLOW = re.compile(r"more than 50 classes")


def _overflow(d: dict) -> bool:
    return (not d.get("courses")) and bool(_OVERFLOW.search(d.get("notice") or ""))


def query(sis: Sis, subject: str, catalog: str | None = None, match: str | None = None) -> dict:
    last = None
    for attempt in range(4):
        try:
            return sis.class_search(term=TERM, subject=subject, catalog=catalog,
                                    match=match, open_only=True)
        except SystemExit as e:                 # hard refusal from the CLI layer
            return {"courses": [], "notice": str(e)}
        except Exception as e:                  # transient network / re-login
            last = e
            time.sleep(2 + attempt * 2)
    raise last  # type: ignore[misc]


def collect(sis: Sis, subject: str, lo: int, hi: int) -> list[dict]:
    """All courses with lo <= catalog <= hi, every query kept under 50 classes."""
    if lo > hi:
        return []
    a = query(sis, subject, str(lo), "G")        # catalog >= lo
    if _overflow(a):
        mid = (lo + hi) // 2
        return collect(sis, subject, lo, mid) + collect(sis, subject, mid + 1, hi)
    if hi >= 9999:
        return a["courses"]
    b = query(sis, subject, str(hi + 1), "G")    # catalog >= hi+1 (outside range)
    if _overflow(b):
        mid = (lo + hi) // 2
        return collect(sis, subject, lo, mid) + collect(sis, subject, mid + 1, hi)
    outside = {c["course"] for c in b["courses"]}
    return [c for c in a["courses"] if c["course"] not in outside]


def fetch_subject(sis: Sis, subject: str) -> list[dict]:
    r = query(sis, subject)
    if not _overflow(r):
        return r["courses"]
    got = collect(sis, subject, 0, 9999)
    if not got:
        print(f"  ! {subject}: bisect returned nothing (subject alone overflowed)", flush=True)
    return got


def get_subjects(sis: Sis) -> list[str]:
    if os.path.exists(SUBJECTS_FILE):
        return json.load(open(SUBJECTS_FILE, encoding="utf-8"))
    html = sis.component_html("class_search")
    i = html.find("SSR_CLSRCH_WRK_SUBJECT$0")
    seg = html[i:i + 400000]
    j = seg.find("<select")
    k = seg.find("</select>", j)
    opts = re.findall(r"<option[^>]*?value=['\"]?([^'\" >]*)[^>]*>([^<]*)</option>", seg[j:k])
    subs = sorted({v for v, _ in opts if v and v.isalpha()})
    json.dump(subs, open(SUBJECTS_FILE, "w", encoding="utf-8"), indent=1)
    return subs


# ---------- normalisation ----------

_COURSE_RE = re.compile(r"^([A-Z]+)\s+(\w+)\s+-\s+(.+)$")
_SECTION_RE = re.compile(r"^([A-Z0-9]+)-([A-Z]+)\((\d+)\)$")
_TIME_RE = re.compile(r"^([A-Za-z]{2})\s+(\d{1,2}):(\d{2})\s*(AM|PM)\s*-\s*(\d{1,2}):(\d{2})\s*(AM|PM)$")


def _hm(h: str, m: str, ampm: str) -> str:
    hh = int(h) % 12
    if ampm.upper() == "PM":
        hh += 12
    return f"{hh:02d}:{m}"


def parse_time(raw: str) -> dict | None:
    m = _TIME_RE.match(raw.strip())
    if not m:
        return None
    d, h1, m1, p1, h2, m2, p2 = m.groups()
    return {"day": d[:2].capitalize(), "start": _hm(h1, m1, p1), "end": _hm(h2, m2, p2), "raw": raw.strip()}


def normalise(courses: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for c in courses:
        cm = _COURSE_RE.match(c["course"])
        if not cm:
            continue
        subject, catalog, title = cm.groups()
        code = f"{subject} {catalog}"
        entry = out.setdefault(code, {"code": code, "subject": subject,
                                      "catalog": catalog, "title": title.strip(),
                                      "sections": {}})
        for s in c["sections"]:
            sm = _SECTION_RE.match(s["section"])
            if not sm:
                continue
            sec, typ, num = sm.groups()
            entry["sections"][num] = {
                "class_number": num,
                "section": sec,
                "type": typ,
                "meetings": [t for t in (parse_time(x) for x in s["times"]) if t],
                "room": s.get("room"),
                "instructor": s.get("instructor"),
            }
    for e in out.values():
        e["sections"] = list(e["sections"].values())
    return out


def main() -> int:
    only = None
    if "--subject" in sys.argv:
        only = sys.argv[sys.argv.index("--subject") + 1].upper()

    sis = Sis()
    sis.ensure_session()
    subjects = get_subjects(sis)
    if only:
        subjects = [only]
    print(f"term={TERM} subjects={len(subjects)}", flush=True)

    all_courses: dict[str, dict] = {}
    for n, subject in enumerate(subjects, 1):
        part = os.path.join(PARTS, f"{subject}.json")
        if os.path.exists(part):
            courses = json.load(open(part, encoding="utf-8"))
        else:
            t0 = time.time()
            courses = fetch_subject(sis, subject)
            json.dump(courses, open(part, "w", encoding="utf-8"), ensure_ascii=False)
            print(f"[{n}/{len(subjects)}] {subject}: {len(courses)} course-rows "
                  f"({time.time()-t0:.1f}s)", flush=True)
        all_courses.update(normalise(courses))

    merged = {"term": TERM, "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "count": len(all_courses), "courses": list(all_courses.values())}
    json.dump(merged, open(COURSES_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"wrote {COURSES_FILE}: {len(all_courses)} courses", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
