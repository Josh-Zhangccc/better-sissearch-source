#!/usr/bin/env python3
"""Build data/courses.json for BetterSISSearch: every course + section of one term.

Why this is not a plain loop over subjects
------------------------------------------
SIS refuses any Class Search whose result matches more than 50 classes (a class
is one course-section row). A subject such as MAT therefore cannot be fetched
in one go. Decomposition, in order of cost:

1. Catalog bisection with the two one-sided operators the form offers —
   `greater than or equal to` (G) and `less than or equal to` (T). A bucket
   [lo, hi] is answerable as G(lo) - G(hi+1) when that suffix fits, or as
   T(hi) - T(lo-1) when that prefix fits.
2. A stuck bucket is partitioned by a per-class dimension from the "Additional
   Search Criteria" panel — component (LEC/TUT/...), units, campus, location,
   instruction mode — each of which every class takes exactly one value of, so
   the partition is complete and duplicate-free. Day-of-week is the last
   resort (a class may meet several days; duplicates are folded by class
   number, and a section with no meeting day can only be reached without it).
3. `catalog = <number>` alone can still overflow when one course carries more
   than 50 sections (MAT 1002); (2) is what splits those.

Only the change-event, the search button and "View All Sections" are posted —
no cart, no enrollment, no state change.

Usage:
  python scrape_full.py                     # every subject (per-subject cache)
  python scrape_full.py --only MAT CSC      # a few subjects
  python scrape_full.py --no-expand         # skip View-All-Sections expansion
  python scrape_full.py --out data/x.json   # alternate output file
"""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sissearch as ss                    # noqa: E402
import scrape as base                     # noqa: E402

TERM = ss.TERM
DATA = os.path.join(HERE, "data")
os.makedirs(DATA, exist_ok=True)
PARTS = os.path.join(DATA, "parts")
os.makedirs(PARTS, exist_ok=True)
SUBJECTS_FILE = os.path.join(DATA, "subjects.json")
COURSES_FILE = os.path.join(DATA, "courses.json")
FAIL_FILE = os.path.join(DATA, "failures.json")

# ---- partition dimensions (Additional Search Criteria) ----
COMPONENTS = ["LEC", "TUT", "LAB", "SUP", "SEM", "DIS", "STD", "PRC", "THE",
              "RSC", "IND", "FLD", "INT", "CLN", "CLC", "CLP", "CON", "ELE",
              "EXM", "OPR", "PRA", "RES", "STU", "WKS"]
UNIT_RANGES = [("0", "1"), ("1", "2"), ("2", "3"), ("3", "4"), ("4", "5"),
               ("5", "10"), ("10", "99")]
CAMPUSES = ["MAIN", "SHATI", "CUHK"]
LOCATIONS = ["FUTIAN", "MAIN", "SHATIAN"]
MODES = ["E", "P", "I", "T"]
DAYS = ["MON", "TUES", "WED", "THURS", "FRI", "SAT", "SUN"]


def _dims(extra: dict) -> list[tuple[str, list[dict]]]:
    """Partition candidates not yet applied, as (name, [ {field: value} ])."""
    out: list[tuple[str, list[dict]]] = []
    if ss.COMP not in extra:
        out.append(("component", [{ss.COMP: v} for v in COMPONENTS]))
    if ss.UNITS_MIN not in extra:
        out.append(("units", [{ss.UNITS_MIN_OP: "GE", ss.UNITS_MIN: lo,
                               ss.UNITS_MAX_OP: "LT", ss.UNITS_MAX: hi}
                              for lo, hi in UNIT_RANGES]))
    if ss.CAMPUS not in extra:
        out.append(("campus", [{ss.CAMPUS: v} for v in CAMPUSES]))
    if ss.LOCN not in extra:
        out.append(("location", [{ss.LOCN: v} for v in LOCATIONS]))
    if ss.INSTR_MODE not in extra:
        out.append(("mode", [{ss.INSTR_MODE: v} for v in MODES]))
    if ss.DAYS_OP not in extra:
        out.append(("day", [{ss.DAYS_OP: "J", ss.DAY_FIELDS[d]: "Y"} for d in DAYS]))
    return out


class Scraper:
    def __init__(self, expand: bool = True, verbose: bool = False,
                 query_cap: int = 400):
        self.f = ss.Finder()
        self.expand = expand
        self.verbose = verbose
        self.query_cap = query_cap
        self.failures: list[dict] = []
        self.unreachable: list[dict] = []
        self.empty: list[str] = []
        self.over_cap = False
        self._subject_start = 0

    # ---------- one query, with expansion of the rows we keep ----------
    def q(self, subject, catalog=None, match=None, extra=None) -> dict:
        if self.query_cap and self.f.queries - self._subject_start > self.query_cap:
            self.over_cap = True
            raise RuntimeError(f"query cap {self.query_cap} exceeded")
        t0 = time.time()
        d = self.f.search(subject, catalog, match, extra)
        if self.verbose:
            n = len(d.get("courses") or [])
            tag = "OVF" if ss.overflow(d) else str(n)
            ex = " ".join(f"{k.split('$')[-1] if '$' in k else k}={v}"
                          for k, v in (extra or {}).items())
            print(f"      q#{self.f.queries} {subject} cat={catalog} "
                  f"{match or ''} {ex} -> {tag} [{time.time()-t0:.1f}s]", flush=True)
        return d

    def finalize(self, courses: list[dict], d: dict) -> list[dict]:
        """Expand View-All-Sections for the rows that survive into the answer."""
        if not self.expand:
            return courses
        return self.f.expand(courses, d)

    # ---------- catalog bisection ----------
    def solve(self, subject: str, lo: int, hi: int,
              extra: dict, depth: int = 0) -> list[dict]:
        """Every course row with lo <= catalog <= hi under `extra`.

        Ordering matters for data completeness: "View All Sections" is expanded
        from the payload of the *last* request, and every request advances the
        component state, so the bounding query whose result is kept must be the
        final request of the pair. Hence the excluded bound (G(hi+1) / T(lo-1))
        is asked first and the kept bound second.
        """
        if lo > hi:
            return []
        if depth > 60:
            self.unreachable.append({"subject": subject, "lo": lo, "hi": hi,
                                     "extra": dict(extra), "why": "depth"})
            return []
        # 0) the range is "everything under these filters": ask directly
        if lo <= 0 and hi >= 9999:
            d = self.q(subject, None, None, extra)
            if not ss.overflow(d):
                return self.finalize(d["courses"], d)
            return self.partition(subject, lo, hi, extra, depth)
        # 1) suffix bound: catalog >= lo   (answer = G(lo) - G(hi+1))
        if lo > 0:
            if hi < 9999:
                b = self.q(subject, hi + 1, "G", extra)
                if not ss.overflow(b):
                    a = self.q(subject, lo, "G", extra)
                    if not ss.overflow(a):
                        drop = {c["course"] for c in b["courses"]}
                        return self.finalize([c for c in a["courses"]
                                              if c["course"] not in drop], a)
            else:
                a = self.q(subject, lo, "G", extra)
                if not ss.overflow(a):
                    return self.finalize(a["courses"], a)
        # 2) prefix bound: catalog <= hi  (answer = T(hi) - T(lo-1))
        if hi < 9999:
            if lo > 0:
                d = self.q(subject, lo - 1, "T", extra)
                if not ss.overflow(d):
                    c = self.q(subject, hi, "T", extra)
                    if not ss.overflow(c):
                        drop = {x["course"] for x in d["courses"]}
                        return self.finalize([x for x in c["courses"]
                                              if x["course"] not in drop], c)
            else:
                c = self.q(subject, hi, "T", extra)
                if not ss.overflow(c):
                    return self.finalize(c["courses"], c)
        # 3) neither one-sided bound fits
        return self.partition(subject, lo, hi, extra, depth)

    def partition(self, subject: str, lo: int, hi: int,
                  extra: dict, depth: int) -> list[dict]:
        """Split a stuck bucket by a per-class dimension, else bisect the number."""
        dims = _dims(extra)
        if dims:
            if self.verbose:
                print(f"    split[{depth}] {subject} [{lo},{hi}] by {dims[0][0]}", flush=True)
            rows: list[dict] = []
            for part in dims[0][1]:
                e2 = dict(extra)
                e2.update(part)
                rows.extend(self.solve(subject, lo, hi, e2, depth + 1))
            return rows
        if lo < hi:
            mid = (lo + hi) // 2
            return (self.solve(subject, lo, mid, extra, depth + 1)
                    + self.solve(subject, mid + 1, hi, extra, depth + 1))
        self.unreachable.append({"subject": subject, "lo": lo, "hi": hi,
                                 "extra": dict(extra), "why": "single"})
        return []

    # ---------- one subject ----------
    def fetch(self, subject: str) -> list[dict]:
        return self.solve(subject, 0, 9999, {})

    def run(self, subjects: list[str]) -> list[dict]:
        all_courses: dict[str, dict] = {}
        t_all = time.time()
        for n, subject in enumerate(subjects, 1):
            part = os.path.join(PARTS, f"{subject}.json")
            if os.path.exists(part):
                rows = json.load(open(part, encoding="utf-8"))["rows"]
                all_courses.update(self._merge_rows(rows))
                print(f"[{n}/{len(subjects)}] {subject}: {len(rows)} course-rows "
                      f"[cached]", flush=True)
                continue
            t0 = time.time()
            q0, e0 = self.f.queries, self.f.expansions
            self._subject_start = self.f.queries
            self.f.ensure_form()
            try:
                rows = self.fetch(subject)
            except (Exception, SystemExit) as e:  # never abort the whole run
                self.failures.append({"subject": subject,
                                      "error": f"{type(e).__name__}: {e}"})
                print(f"[{n}/{len(subjects)}] {subject}: FAILED "
                      f"{type(e).__name__}: {e}", flush=True)
                continue
            if not rows:
                self.empty.append(subject)
            rows = [{"course": c["course"],
                     "sections": [dict(s) for s in c["sections"]]} for c in rows]
            json.dump({"subject": subject, "rows": rows},
                      open(part, "w", encoding="utf-8"), ensure_ascii=False)
            secs = sum(len(r["sections"]) for r in rows)
            print(f"[{n}/{len(subjects)}] {subject}: {len(rows)} course-rows, "
                  f"{secs} sections ({self.f.queries - q0} q, "
                  f"{self.f.expansions - e0} exp, {time.time() - t0:.1f}s)", flush=True)
            all_courses.update(self._merge_rows(rows))
        print(f"-- {len(subjects)} subjects in {time.time() - t_all:.0f}s, "
              f"{self.f.queries} queries, {self.f.expansions} expansions", flush=True)
        return list(all_courses.values())

    @staticmethod
    def _merge_rows(rows: list[dict]) -> dict[str, dict]:
        """Fold rows into {course title: row}, unioning sections by section id."""
        out: dict[str, dict] = {}
        for r in rows:
            entry = out.setdefault(r["course"], {"course": r["course"], "sections": {}})
            for s in r["sections"]:
                entry["sections"][s["section"]] = s
        return out


def main() -> int:
    only = None
    if "--only" in sys.argv:
        i = sys.argv.index("--only")
        only = [s.upper() for s in sys.argv[i + 1:] if not s.startswith("--")]
    expand = "--no-expand" not in sys.argv
    verbose = "--verbose" in sys.argv
    out = COURSES_FILE
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    sc = Scraper(expand=expand, verbose=verbose)
    subjects = base.get_subjects(sc.f.sis) if not os.path.exists(SUBJECTS_FILE) \
        else json.load(open(SUBJECTS_FILE, encoding="utf-8"))
    if only:
        subjects = [s for s in subjects if s in only] or only
    print(f"term={TERM} subjects={len(subjects)} expand={expand}", flush=True)

    courses = sc.run(subjects)
    normalised, odd = ss.normalise([{"course": c["course"],
                                     "sections": list(c["sections"].values())}
                                    for c in courses])
    seen: dict[str, str] = {}
    dups = []
    for code, e in normalised.items():
        for s in e["sections"]:
            cn = s["class_number"]
            if cn in seen and seen[cn] != code:
                dups.append({"class_number": cn, "courses": [seen[cn], code]})
            seen[cn] = code
    covered = sorted({e["subject"] for e in normalised.values()})
    merged = {"term": TERM,
              "snapshot_date": time.strftime("%Y-%m-%d"),
              "count": len(normalised),
              "courses": sorted(normalised.values(),
                                key=lambda c: (c["subject"], c["catalog"])),
              "subjects": covered}
    json.dump(merged, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    total_sections = sum(len(e["sections"]) for e in normalised.values())
    print(f"wrote {out}: {len(normalised)} courses, {total_sections} sections",
          flush=True)
    print(f"subjects covered: {len(covered)}  empty={len(sc.empty)}  "
          f"failures={len(sc.failures)}  unreachable={len(sc.unreachable)}  "
          f"unparsed_labels={len(odd)}", flush=True)
    if sc.failures or sc.unreachable or sc.empty or odd:
        json.dump({"failures": sc.failures, "unreachable": sc.unreachable,
                   "empty": sc.empty, "unparsed_labels": odd[:50]},
                  open(FAIL_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if dups:
        print(f"WARNING duplicate class numbers across courses: {len(dups)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
