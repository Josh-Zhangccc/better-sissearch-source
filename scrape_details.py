#!/usr/bin/env python3
"""Read-only SIS Class Detail capture for BetterSISSearch.

Reads data/courses.json (the Class Search snapshot), opens one representative
section's Class Detail page per course — preferring a LEC section, otherwise
the first section — parses it into the shared `course['detail']` schema and
merges it back into the courses file. The page carries the signed-in student's
name in the portal chrome, so the raw response is never stored: only the
parsed public course fields are cached (data/detail_parts/<SUBJECT>_<CATALOG>.json)
and written into data/courses.json.

SIS read-only discipline: the only new request is the result row's "View
Details" link (`DERIVED_CLSRCH_SSR_CLASSNAME_LONG$N`), a query action posted with
the current result page's component state. No cart, enrollment, drop, swap or
any other write action is ever sent.

Usage:
  python scrape_details.py                          # every course, resume from cache
  python scrape_details.py --subject AIE MAT        # some subjects only
  python scrape_details.py --course "AIE 3007"      # exact course codes
  python scrape_details.py --limit 5                # sample only
  python scrape_details.py --out data/next.json     # alternate output file
  python scrape_details.py --no-write               # refresh parsed cache only

The output's top-level `detail_meta` is refreshed on every write. `snapshot_date`
and any other top-level fields are left untouched (the Class Search refresh owns
them). `--report PATH` additionally writes a machine-readable run summary
(public data only: counts, failures, notes).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sissearch as ss                    # noqa: E402

DATA_DIR = os.path.join(HERE, "data")
COURSES_FILE = os.path.join(DATA_DIR, "courses.json")
DETAIL_PARTS = os.path.join(DATA_DIR, "detail_parts")

# Additional Search Criteria unit buckets (same decomposition the Class Search
# scraper uses). Only needed for the rare course whose single component still
# matches more than SIS's 50-class ceiling.
UNIT_RANGES = [("0", "1"), ("1", "2"), ("2", "3"), ("3", "4"), ("4", "5"),
               ("5", "10"), ("10", "99")]
_DAY_FIELD = {"Mo": "MON", "Tu": "TUES", "We": "WED", "Th": "THURS",
              "Fr": "FRI", "Sa": "SAT", "Su": "SUN"}


class DetailUnavailable(RuntimeError):
    """No result page could expose a usable detail action for the course."""


def section_label(section: dict) -> str:
    """The label SIS renders in the result row, e.g. `L01-LEC(2976)`."""
    return f"{section.get('section')}-{section.get('type')}({section.get('class_number')})"


def pick_representative(sections: list[dict]) -> dict | None:
    """One representative section per course: prefer LEC, otherwise the first."""
    for section in sections or []:
        if (section.get("type") or "").upper() == "LEC":
            return section
    return sections[0] if sections else None


def cache_path(cache_dir: str, code: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", code).strip("_")
    return os.path.join(cache_dir, f"{safe}.json")


def load_cache(cache_dir: str, code: str, *,
               min_date: str | None = None) -> dict | None:
    """One parsed detail from the cache, or None.

    `min_date` (the snapshot date) rejects details fetched for an older
    snapshot, so a 25 Dec refresh can never silently merge 23 Dec details:
    the on-disk cache is reused only while it is as new as the snapshot.
    Callers that pass nothing keep the old unconditional behaviour.
    """
    path = cache_path(cache_dir, code)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            detail = json.load(fh)
    except (OSError, ValueError):
        return None
    if (isinstance(detail, dict)
            and detail.get("source") == "sis-class-detail"
            and isinstance(detail.get("components"), list)):
        if min_date:
            fetched = detail.get("fetched_at")
            if not isinstance(fetched, str) or fetched < min_date:
                return None
        return detail
    return None


def save_cache(cache_dir: str, code: str, detail: dict) -> None:
    """Cache parsed public fields only — never raw HTML."""
    os.makedirs(cache_dir, exist_ok=True)
    path = cache_path(cache_dir, code)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(detail, fh, ensure_ascii=False)
    os.replace(tmp, path)


def find_course_row(d: dict, code: str) -> dict | None:
    for row in d.get("courses") or []:
        title_code = (row.get("course") or "").split(" - ", 1)[0].strip()
        if title_code == code:
            return row
    return None


def _day_filter(section: dict) -> dict:
    for meeting in section.get("meetings") or []:
        field = _DAY_FIELD.get((meeting.get("day") or "").strip())
        if field:
            return {ss.DAYS_OP: "J", ss.DAY_FIELDS[field]: "Y"}
    return {}


def _search_variants(rep: dict):
    """Search filters to try, cheapest first.

    A plain subject+catalog query works for almost every course. If SIS refuses
    it (>50 classes), narrow by the representative's component, then its day,
    then by unit buckets of that component. Every variant only uses read-only
    search criteria.
    """
    yield {}, "plain"
    component = (rep.get("type") or "").strip()
    if not component:
        return
    yield {ss.COMP: component}, f"component={component}"
    day = _day_filter(rep)
    if day:
        extra = {ss.COMP: component}
        extra.update(day)
        yield extra, f"component={component}+day"
    for lo, hi in UNIT_RANGES:
        yield ({ss.COMP: component, ss.UNITS_MIN_OP: "GE", ss.UNITS_MIN: lo,
                ss.UNITS_MAX_OP: "LT", ss.UNITS_MAX: hi},
               f"component={component}+units[{lo},{hi})")


def locate_section(f: ss.Finder, course: dict, rep: dict,
                   verbose: bool = False):
    """Return (search_result, picked_row, variant) for the course's detail.

    `picked_row` is from sissearch.pick_detail_action and carries the actual
    live section label, so a refreshed class number is used rather than the
    possibly stale one in courses.json.
    """
    code = course["code"]
    wanted = section_label(rep)
    problems: list[str] = []
    for extra, desc in _search_variants(rep):
        d = f.search(course["subject"], course["catalog"], extra=extra or None)
        if ss.overflow(d):
            problems.append(f"{desc}: more than 50 classes")
            if verbose:
                print(f"      {desc}: overflow", flush=True)
            continue
        row = find_course_row(d, code)
        if row is None:
            problems.append(f"{desc}: course row not on page")
            if verbose:
                print(f"      {desc}: course row missing", flush=True)
            continue
        actions = ss.parse_detail_actions(d.get("_payload") or "")
        pick = ss.pick_detail_action(actions, label=wanted,
                                     section=rep.get("section"),
                                     type=rep.get("type"),
                                     class_number=rep.get("class_number"))
        rep_type = (rep.get("type") or "").upper()
        wants_expand = pick is None or (
            bool(rep_type) and pick["type"].upper() != rep_type)
        if wants_expand and row.get("view_all_action"):
            # SIS renders only the first 3 sections; expand to reach the
            # representative when it sits deeper in the course's section list,
            # or when only a non-representative component is on screen.
            f.expand([row], d)
            actions = ss.parse_detail_actions(d.get("_payload") or "")
            pick = ss.pick_detail_action(actions, label=wanted,
                                         section=rep.get("section"),
                                         type=rep.get("type"),
                                         class_number=rep.get("class_number"))
        if pick is not None:
            return d, pick, desc
        problems.append(f"{desc}: no detail action for the representative")
        if verbose:
            print(f"      {desc}: actions={list(actions)}", flush=True)
    raise DetailUnavailable("; ".join(problems) or "no detail action found")


def fetch_course(f: ss.Finder, course: dict, *, fetched_at: str,
                 verbose: bool = False) -> tuple[dict, dict]:
    """Fetch + parse one course's representative Class Detail page."""
    sections = course.get("sections") or []
    rep = pick_representative(sections)
    if rep is None:
        raise DetailUnavailable("course has no sections to pick from")
    last: Exception | None = None
    for attempt in range(3):
        try:
            d, pick, variant = locate_section(f, course, rep, verbose=verbose)
            response = f.detail(d, pick["action"])
            identity = ss.detail_identity(response)
            mismatches = []
            if identity.get("code") and identity["code"] != course["code"]:
                mismatches.append(f"course {identity['code']!r}")
            if identity.get("section") and identity["section"] != pick["section"]:
                mismatches.append(f"section {identity['section']!r}")
            if (identity.get("class_number")
                    and identity["class_number"] != pick["class_number"]):
                mismatches.append(f"class number {identity['class_number']!r}")
            if mismatches:
                raise ss.DetailParseError(
                    "detail response is not for the picked row "
                    f"({course['code']} {pick['label']}): got "
                    + ", ".join(mismatches))
            detail = ss.parse_class_detail(response, sample_section=pick["label"],
                                           fetched_at=fetched_at)
            info = {"representative": section_label(rep), "variant": variant,
                    "pick": pick, "attempts": attempt + 1}
            if pick["label"] != section_label(rep) and verbose:
                print(f"      note: used {pick['label']} ({pick['matched']}) "
                      f"instead of stored {section_label(rep)}", flush=True)
            return detail, info
        except DetailUnavailable:
            raise
        except (Exception, SystemExit) as exc:   # transient/network/parse
            last = exc
            time.sleep(1.5 * (attempt + 1))
            try:
                f.ensure_form()
            except Exception:
                pass
    raise RuntimeError(f"{type(last).__name__}: {last}")


def _norm_code(value: str) -> str:
    value = re.sub(r"\s+", " ", value.strip().upper())
    m = re.fullmatch(r"([A-Z]+)(\d+[A-Z]?)", value)
    return f"{m.group(1)} {m.group(2)}" if m else value


def _select_courses(courses: list[dict], subjects: list[str] | None,
                    codes: list[str] | None, offset: int,
                    limit: int | None) -> list[dict]:
    selected = list(courses)
    if subjects:
        wanted = {s.strip().upper() for s in subjects}
        selected = [c for c in selected if (c.get("subject") or "").upper() in wanted]
    if codes:
        wanted_codes = {_norm_code(c) for c in codes}
        selected = [c for c in selected if c.get("code") in wanted_codes]
    if offset:
        selected = selected[offset:]
    if limit is not None:
        selected = selected[:max(limit, 0)]
    return selected


def _write_json_atomic(path: str, data: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    os.replace(tmp, path)


def _consistency_notes(courses: list[dict]) -> list[str]:
    """Flag SIS-side disagreements that survive a successful fetch.

    A detail page may require a component type that the Class Search snapshot
    has no section for (observed live: DDA 6110 requires TUT, search lists
    only LEC). Neither side is altered — the detail requirement is the page's
    own text and the section list is the Class Search snapshot — so the
    disagreement is recorded in `detail_meta.notes` for the reader.
    """
    notes: list[str] = []
    for course in courses:
        detail = course.get("detail")
        if not isinstance(detail, dict):
            continue
        section_types = {(s.get("type") or "").upper()
                         for s in course.get("sections") or []}
        for component in detail.get("required_components") or []:
            if (component or "").upper() not in section_types:
                have = ", ".join(sorted(t for t in section_types if t)) or "none"
                notes.append(
                    f"{course['code']}: detail requires {component} but "
                    f"Class Search sections have only {have}")
        labels = {section_label(s) for s in course.get("sections") or []}
        sample = detail.get("sample_section")
        if sample and labels and sample not in labels:
            notes.append(
                f"{course['code']}: detail fetched from {sample}, which is not "
                f"one of the stored section labels ({', '.join(sorted(labels))})")
    return notes


def _collect_notes(courses: list[dict], failures: list[dict],
                   fallbacks: list[str]) -> list[str]:
    notes: list[str] = []
    for course in courses:
        detail = course.get("detail")
        if not isinstance(detail, dict):
            continue
        for note in detail.get("notes") or []:
            notes.append(f"{course['code']}: {note}")
    notes.extend(fallbacks)
    for failure in failures:
        notes.append(f"{failure['code']}: {failure['error']}")
    notes.extend(_consistency_notes(courses))
    return list(dict.fromkeys(notes))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--courses", default=COURSES_FILE,
                    help=f"input courses JSON (default: {COURSES_FILE})")
    ap.add_argument("--out", default=None,
                    help="output courses JSON (default: same as --courses)")
    ap.add_argument("--cache-dir", default=DETAIL_PARTS,
                    help=f"parsed-detail cache directory (default: {DETAIL_PARTS})")
    ap.add_argument("--subject", nargs="+", help="only these subject codes")
    ap.add_argument("--course", nargs="+",
                    help='only these course codes, e.g. "AIE 3007" (space optional)')
    ap.add_argument("--limit", type=int, help="process at most N selected courses")
    ap.add_argument("--offset", type=int, default=0, help="skip the first N selected courses")
    ap.add_argument("--refresh", action="store_true",
                    help="ignore the per-course cache and refetch")
    ap.add_argument("--no-cache", action="store_true",
                    help="do not read or write the per-course cache")
    ap.add_argument("--no-write", action="store_true",
                    help="do not write the output courses JSON")
    ap.add_argument("--no-meta", action="store_true",
                    help="do not refresh top-level detail_meta")
    ap.add_argument("--report", default=None,
                    help="optional path for a run summary JSON")
    ap.add_argument("--delay", type=float, default=0.4,
                    help="pause between courses (seconds; default 0.4)")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    if not os.path.exists(args.courses):
        print(f"courses file not found: {args.courses}", file=sys.stderr)
        return 2
    with open(args.courses, encoding="utf-8") as fh:
        data = json.load(fh)
    courses = data.get("courses") or []
    selected = _select_courses(courses, args.subject, args.course,
                               args.offset, args.limit)
    if not selected:
        print("no courses selected — check --subject / --course / --limit", file=sys.stderr)
        return 2

    fetched_at = time.strftime("%Y-%m-%d")
    out_path = args.out or args.courses
    stats = {"fetched": 0, "cached": 0, "reused": 0, "failed": 0}
    failures: list[dict] = []
    fallbacks: list[str] = []
    finder: ss.Finder | None = None       # opened lazily: a cached-only merge stays offline
    print(f"selected={len(selected)} courses (of {len(courses)}) "
          f"cache={args.cache_dir} out={out_path}", flush=True)

    for number, course in enumerate(selected, 1):
        code = course["code"]
        t0 = time.time()
        cached = None if (args.refresh or args.no_cache) else load_cache(
            args.cache_dir, code, min_date=data.get("snapshot_date"))
        if cached is not None:
            course["detail"] = cached
            stats["cached"] += 1
            print(f"[{number}/{len(selected)}] {code}: cached", flush=True)
            continue
        if course.get("detail") and not args.refresh and args.no_cache:
            # --no-cache with an existing merged detail: keep it when not refreshing.
            stats["reused"] += 1
            print(f"[{number}/{len(selected)}] {code}: existing detail kept", flush=True)
            continue
        try:
            if finder is None:
                finder = ss.Finder()
            detail, info = fetch_course(finder, course, fetched_at=fetched_at,
                                        verbose=args.verbose)
        except (Exception, SystemExit) as exc:
            stats["failed"] += 1
            message = f"{type(exc).__name__}: {exc}"
            failures.append({"code": code, "error": message})
            print(f"[{number}/{len(selected)}] {code}: FAILED {message}", flush=True)
            if finder is not None:
                try:
                    finder.ensure_form()      # leave the component on the entry form
                except Exception:
                    pass
            continue
        course["detail"] = detail
        stats["fetched"] += 1
        if not args.no_cache:
            save_cache(args.cache_dir, code, detail)
        pick = info["pick"]
        if pick["label"] != info["representative"]:
            fallbacks.append(
                f"{code}: used {pick['label']} instead of stored "
                f"{info['representative']} ({pick['matched']})")
        print(f"[{number}/{len(selected)}] {code}: {pick['label']} "
              f"({info['variant']}, {time.time() - t0:.1f}s)", flush=True)
        if args.delay:
            time.sleep(args.delay)

    notes = _collect_notes(courses, failures, fallbacks)
    if not args.no_meta:
        data["detail_meta"] = {
            "source": "sis-class-detail",
            "fetched_at": fetched_at,
            "courses_total": len(courses),
            "courses_with_detail": sum(
                1 for c in courses if isinstance(c.get("detail"), dict)),
            "notes": notes,
        }

    if not args.no_write:
        _write_json_atomic(out_path, data)
        if args.no_meta:
            print(f"wrote {out_path}", flush=True)
        else:
            print(f"wrote {out_path}: "
                  f"{data['detail_meta']['courses_with_detail']}"
                  f"/{len(courses)} courses with detail", flush=True)
    if args.report:
        report = {"fetched_at": fetched_at, "selected": len(selected),
                  "stats": stats, "failures": failures, "fallbacks": fallbacks,
                  "notes": notes, "out": None if args.no_write else out_path}
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=1)
        print(f"report: {args.report}", flush=True)
    print(f"done: fetched={stats['fetched']} cached={stats['cached']} "
          f"reused={stats['reused']} failed={stats['failed']} "
          f"fallbacks={len(fallbacks)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
