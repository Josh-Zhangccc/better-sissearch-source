#!/usr/bin/env python3
"""Static checks for the SIS Class Detail data in `data/courses.json`.

Runs offline. It verifies the detail schema, coverage metadata, that every
requirement line survives classification, that component type codes use the
same vocabulary as Class Search section types (or are explicitly kept as an
unmapped label), and that no raw SIS HTML leaked into the snapshot or the
parsed-detail cache.

Usage:
  python3 verify_details.py
  python3 verify_details.py --data data/courses.json --cache-dir data/detail_parts
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATA = os.path.join(HERE, "data", "courses.json")
DEFAULT_CACHE = os.path.join(HERE, "data", "detail_parts")

REQUIREMENT_KINDS = {
    "target_students", "prerequisite", "corequisite", "exclusion", "other",
}
DETAIL_KEYS = {
    "units", "components", "required_components", "requirements",
    "requirements_text", "grading", "instruction_mode", "medium_of_instruction",
    "class_dates", "description", "sample_section", "source", "fetched_at",
    "notes",
}
STRING_OR_NULL = (
    "grading", "instruction_mode", "medium_of_instruction", "class_dates",
    "description",
)
SAMPLE_RE = re.compile(r"^([A-Za-z0-9]+)-([A-Z]+)\((\d+)\)$")
DATES_RE = re.compile(r"^\d{2}/\d{2}/\d{4} - \d{2}/\d{2}/\d{4}$")
# Markers for raw SIS payloads. Course text is public and plain, so these
# should never appear in the snapshot or a parsed cache.
HTML_MARKERS = (
    "<html", "<!doctype", "<script", "<div", "<span", "<br", "<table",
    "win0div", "PSHYPERLINK", "DERIVED_CLSRCH", "SSR_CLS_DTL_WRK",
)
PII_MARKERS = ("Test Student",)


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)


def _date_ok(value) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _cache_path(cache_dir: str, code: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", code).strip("_")
    return os.path.join(cache_dir, f"{safe}.json")


def _check_text_payload(kind: str, value: str, where: str, report: Report) -> None:
    lowered = value.lower()
    for marker in HTML_MARKERS:
        if marker.lower() in lowered:
            report.error(f"{where}: raw SIS HTML marker {marker!r} found in {kind}")
            break
    for marker in PII_MARKERS:
        if marker in value:
            report.error(f"{where}: portal-only fixture text {marker!r} found in {kind}")


def _check_detail(detail, course: dict, section_types: set[str],
                  report: Report) -> None:
    code = course.get("code", "?")
    where = f"{code} detail"
    if not isinstance(detail, dict):
        report.error(f"{where}: not an object")
        return

    unknown = sorted(set(detail) - DETAIL_KEYS)
    if unknown:
        report.error(f"{where}: unexpected field(s) {unknown}")

    units = detail.get("units")
    if units is not None and (isinstance(units, bool)
                              or not isinstance(units, (int, float))):
        report.error(f"{where}: units must be a number or null, got {units!r}")

    for field in STRING_OR_NULL:
        value = detail.get(field)
        if value is not None and not isinstance(value, str):
            report.error(f"{where}: {field} must be a string or null")

    if not isinstance(detail.get("requirements_text"), str):
        report.error(f"{where}: requirements_text must be a string")
    if not isinstance(detail.get("sample_section"), str):
        report.error(f"{where}: sample_section must be a string")

    if detail.get("source") != "sis-class-detail":
        report.error(f"{where}: source must be 'sis-class-detail'")
    if not _date_ok(detail.get("fetched_at")):
        report.error(f"{where}: fetched_at is not YYYY-MM-DD")
    class_dates = detail.get("class_dates")
    if isinstance(class_dates, str) and class_dates and not DATES_RE.match(class_dates):
        report.warn(f"{where}: class_dates has an unusual shape: {class_dates!r}")

    notes = detail.get("notes")
    notes_text = ""
    if notes is not None:
        if not isinstance(notes, list) or not all(isinstance(x, str) for x in notes):
            report.error(f"{where}: notes must be a list of strings")
        else:
            notes_text = "\n".join(notes)

    components = detail.get("components")
    if not isinstance(components, list):
        report.error(f"{where}: components must be a list")
        components = []
    mapped_required: list[str] = []
    for index, component in enumerate(components):
        cw = f"{where} component[{index}]"
        if not isinstance(component, dict):
            report.error(f"{cw}: not an object")
            continue
        if set(component) != {"type", "label", "required"}:
            report.error(f"{cw}: keys must be type/label/required")
        ctype, clabel, required = (component.get("type"), component.get("label"),
                                   component.get("required"))
        if not isinstance(ctype, str) or not ctype:
            report.error(f"{cw}: type must be a non-empty string")
            continue
        if not isinstance(clabel, str) or not clabel:
            report.error(f"{cw}: label must be a non-empty string")
        if not isinstance(required, bool):
            report.error(f"{cw}: required must be a boolean")
        if ctype in section_types:
            if required:
                mapped_required.append(ctype)
        elif clabel and ctype == clabel:
            # Explicit, documented fallback: label kept, type code not guessed.
            needle = f"component label {clabel!r} has no known type code"
            if needle not in notes_text:
                report.error(f"{cw}: unmapped component label has no note")
        else:
            report.error(
                f"{cw}: type {ctype!r} is not a Class Search section type code")

    required = detail.get("required_components")
    if not isinstance(required, list) or not all(
            isinstance(x, str) and x for x in required):
        report.error(f"{where}: required_components must be a list of strings")
    else:
        if len(set(required)) != len(required):
            report.error(f"{where}: duplicate required_components")
        expected = list(dict.fromkeys(mapped_required))
        if required != expected:
            report.error(
                f"{where}: required_components {required} != required mapped "
                f"components {expected}")
        course_types = {s.get("type") for s in course.get("sections") or []}
        if any(x not in course_types for x in required):
            missing = [x for x in required if x not in course_types]
            report.warn(
                f"{where}: detail requires {missing} but Class Search has "
                f"only {sorted(t for t in course_types if t)} (kept; noted in "
                "detail_meta)")

    requirements = detail.get("requirements")
    if not isinstance(requirements, list):
        report.error(f"{where}: requirements must be a list")
        requirements = []
    for index, requirement in enumerate(requirements):
        rw = f"{where} requirement[{index}]"
        if not isinstance(requirement, dict) or set(requirement) != {"kind", "text"}:
            report.error(f"{rw}: must be an object with kind/text")
            continue
        if requirement.get("kind") not in REQUIREMENT_KINDS:
            report.error(f"{rw}: unknown kind {requirement.get('kind')!r}")
        text = requirement.get("text")
        if not isinstance(text, str) or not text.strip():
            report.error(f"{rw}: text must be a non-empty string")
            continue
        _check_text_payload("requirement", text, rw, report)
    joined = " / ".join(
        r["text"] for r in requirements
        if isinstance(r, dict) and isinstance(r.get("text"), str))
    if isinstance(detail.get("requirements_text"), str) and joined != detail["requirements_text"]:
        report.error(
            f"{where}: requirements_text does not equal all requirement lines "
            "joined by ' / ' (a line may have been dropped)")

    for field in ("grading", "instruction_mode", "medium_of_instruction",
                  "description", "sample_section"):
        value = detail.get(field)
        if isinstance(value, str):
            _check_text_payload(field, value, where, report)

    sample = detail.get("sample_section")
    if isinstance(sample, str) and sample:
        match = SAMPLE_RE.match(sample)
        if not match:
            report.error(f"{where}: sample_section {sample!r} has an unexpected shape")
        else:
            found = any(
                s.get("section") == match.group(1)
                and s.get("type") == match.group(2)
                and str(s.get("class_number")) == match.group(3)
                for s in course.get("sections") or [])
            if not found:
                report.warn(
                    f"{where}: sample_section {sample!r} is not one of the "
                    "stored section labels (fetch/search race; see detail_meta notes)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default=DEFAULT_DATA)
    parser.add_argument("--cache-dir", default=DEFAULT_CACHE,
                        help="parsed-detail cache; skip with --no-cache")
    parser.add_argument("--no-cache", action="store_true")
    args = parser.parse_args(argv)

    report = Report()
    with open(args.data, encoding="utf-8") as handle:
        data = json.load(handle)

    # ---- top level ----
    if not isinstance(data, dict):
        print("FATAL: top level is not an object", file=sys.stderr)
        return 1
    for field in ("term", "count", "courses", "subjects", "snapshot_date",
                  "detail_meta"):
        if field not in data:
            report.error(f"top-level field {field!r} is missing")
    courses = data.get("courses")
    if not isinstance(courses, list):
        print("FATAL: courses is not a list", file=sys.stderr)
        return 1
    if not isinstance(data.get("subjects"), list):
        report.error("subjects must be a list")
    if data.get("count") != len(courses):
        report.error(f"count {data.get('count')} != len(courses) {len(courses)}")
    if not _date_ok(data.get("snapshot_date")):
        report.error("snapshot_date is not YYYY-MM-DD")
    snapshot_date = data.get("snapshot_date")

    meta = data.get("detail_meta")
    if not isinstance(meta, dict):
        report.error("detail_meta is not an object")
        meta = {}
    for field in ("source", "fetched_at", "courses_total",
                  "courses_with_detail", "notes"):
        if field not in meta:
            report.error(f"detail_meta.{field} is missing")
    if meta.get("source") != "sis-class-detail":
        report.error("detail_meta.source must be 'sis-class-detail'")
    if not _date_ok(meta.get("fetched_at")):
        report.error("detail_meta.fetched_at is not YYYY-MM-DD")
    if meta.get("fetched_at") != snapshot_date:
        report.warn(
            f"detail_meta.fetched_at {meta.get('fetched_at')!r} != "
            f"snapshot_date {snapshot_date!r}")
    notes = meta.get("notes")
    if not isinstance(notes, list) or not all(isinstance(x, str) for x in notes):
        report.error("detail_meta.notes must be a list of strings")
        notes = []

    # ---- sections and type vocabulary ----
    section_types: set[str] = set()
    class_numbers: dict[str, str] = {}
    for course in courses:
        if not isinstance(course, dict):
            report.error("a course entry is not an object")
            continue
        for section in course.get("sections") or []:
            section_type = section.get("type")
            if isinstance(section_type, str) and section_type:
                section_types.add(section_type)
            number = section.get("class_number")
            if number:
                if str(number) in class_numbers:
                    report.error(
                        f"duplicate class_number {number} in "
                        f"{class_numbers[str(number)]} and {course.get('code')}")
                class_numbers[str(number)] = str(course.get("code"))

    # ---- per-course details ----
    detailed = 0
    cached_details: dict[str, dict] = {}
    requirement_kinds: dict[str, int] = {}
    component_types: dict[str, int] = {}
    for course in courses:
        if not isinstance(course, dict):
            continue
        detail = course.get("detail") if "detail" in course else None
        if detail is None:
            continue
        detailed += 1
        if not isinstance(detail, dict):
            report.error(f"{course.get('code')} detail is not an object")
            continue
        _check_detail(detail, course, section_types, report)
        if meta.get("fetched_at") and detail.get("fetched_at") not in (None, meta.get("fetched_at")):
            report.warn(
                f"{course.get('code')}: detail fetched_at {detail.get('fetched_at')!r} "
                f"!= detail_meta.fetched_at {meta.get('fetched_at')!r}")
        for requirement in detail.get("requirements") or []:
            if isinstance(requirement, dict):
                kind = str(requirement.get("kind"))
                requirement_kinds[kind] = requirement_kinds.get(kind, 0) + 1
        for component in detail.get("components") or []:
            if isinstance(component, dict):
                ctype = str(component.get("type"))
                component_types[ctype] = component_types.get(ctype, 0) + 1
        if isinstance(detail, dict):
            cached_details[str(course.get("code"))] = detail

    if meta.get("courses_total") != len(courses):
        report.error(
            f"detail_meta.courses_total {meta.get('courses_total')} != "
            f"len(courses) {len(courses)}")
    if meta.get("courses_with_detail") != detailed:
        report.error(
            f"detail_meta.courses_with_detail {meta.get('courses_with_detail')} != "
            f"actual {detailed}")

    # ---- cache audit: parsed-only, and exactly the details merged into data ----
    cache_files = 0
    if not args.no_cache and args.cache_dir:
        cache_dir = args.cache_dir
        if not os.path.isdir(cache_dir):
            report.error(f"cache directory {cache_dir} does not exist")
        else:
            names = sorted(x for x in os.listdir(cache_dir) if x.endswith(".json"))
            cache_files = len(names)
            expected_names = {
                os.path.basename(_cache_path(cache_dir, code))
                for code in cached_details
            }
            for stale in sorted(set(names) - expected_names):
                report.warn(f"cache file {stale} has no matching course detail")
            for code, detail in cached_details.items():
                path = _cache_path(cache_dir, code)
                if not os.path.exists(path):
                    report.error(f"{code}: no parsed-detail cache file")
                    continue
                try:
                    with open(path, encoding="utf-8") as handle:
                        cached = json.load(handle)
                except (OSError, ValueError) as exc:
                    report.error(f"{code}: cache is not valid JSON ({exc})")
                    continue
                if cached != detail:
                    report.error(
                        f"{code}: cache and data/courses.json detail differ "
                        "(merge not reproducible from cache)")
                raw = json.dumps(cached, ensure_ascii=False).lower()
                for marker in HTML_MARKERS:
                    if marker.lower() in raw:
                        report.error(
                            f"{code}: raw SIS HTML marker {marker!r} in cache")
                        break

    # ---- summary ----
    total = len(courses)
    pct = (100.0 * detailed / total) if total else 0.0
    print(f"term: {data.get('term')}")
    print(f"snapshot_date: {snapshot_date}")
    print(f"detail_meta.fetched_at: {meta.get('fetched_at')}")
    print(f"courses: {total}  sections: {sum(len(c.get('sections') or []) for c in courses)}"
          f"  subjects: {len(data.get('subjects') or [])}")
    print(f"detail coverage: {detailed}/{total} ({pct:.1f}%)")
    print(f"section type codes: {', '.join(sorted(section_types))}")
    print("component types: " + ", ".join(
        f"{key}={value}" for key, value in sorted(component_types.items())))
    print("requirement kinds: " + ", ".join(
        f"{key}={value}" for key, value in sorted(requirement_kinds.items())))
    print(f"detail_meta.notes: {len(notes)}")
    if cache_files:
        print(f"parsed-detail cache files: {cache_files}")
    for warning in report.warnings:
        print(f"WARN  {warning}")
    for error in report.errors:
        print(f"ERROR {error}")
    print(
        f"RESULT: {'FAIL' if report.errors else 'PASS'} "
        f"(errors={len(report.errors)}, warnings={len(report.warnings)})")
    if not report.errors:
        print(
            f"NOTE  detail_meta.notes records {len(notes)} known SIS-side "
            "caveat(s); the remaining warnings above are not in that list.")
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
