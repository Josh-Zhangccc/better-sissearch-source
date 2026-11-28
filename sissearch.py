#!/usr/bin/env python3
"""Read-only SIS Class Search helpers for the BetterSISSearch data build.

Wraps the connector's two-step AJAX Class Search flow and *extends* it with the
"Additional Search Criteria" panel (component / units / campus / location /
instruction mode / day), because a single course such as MAT 1002 can carry
more than 50 sections and then even `catalog = 1002` alone is refused by SIS.

Nothing here writes to SIS: only the change-event, the search button and the
"View All Sections" expansion action are ever posted (all read-only queries).
"""
from __future__ import annotations

import re
import sys
import time

sys.path.insert(0, "/home/april/repo/connectors/cuhksz-cli")

from siscli import parser                      # noqa: E402
from siscli.api import Sis                     # noqa: E402
from siscli.transport import (DeadSession,     # noqa: E402
                              extract_win0_form)

TERM = "2026-27 Term 2"
STRM = "2620"

SUBJ = "SSR_CLSRCH_WRK_SUBJECT$0"
CAT = "SSR_CLSRCH_WRK_CATALOG_NBR$1"
EXACT = "SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$1"
OPEN = "SSR_CLSRCH_WRK_SSR_OPEN_ONLY$chk$3"
CAREER = "SSR_CLSRCH_WRK_ACAD_CAREER$2"
TERMF = "CLASS_SRCH_WRK2_STRM$35$"
ACTION = "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH"
COMP = "SSR_CLSRCH_WRK_SSR_COMPONENT$11"
SESSION = "SSR_CLSRCH_WRK_SESSION_CODE$12"
CAMPUS = "SSR_CLSRCH_WRK_CAMPUS$14"
LOCN = "SSR_CLSRCH_WRK_LOCATION$15"
INSTR_MODE = "SSR_CLSRCH_WRK_INSTRUCTION_MODE$13"
DAYS_OP = "SSR_CLSRCH_WRK_INCLUDE_CLASS_DAYS$6"
UNITS_MIN_OP = "SSR_CLSRCH_WRK_SSR_UNITS_MIN_OPR$10"
UNITS_MIN = "SSR_CLSRCH_WRK_UNITS_MINIMUM$10"
UNITS_MAX_OP = "SSR_CLSRCH_WRK_SSR_UNITS_MAX_OPR$10"
UNITS_MAX = "SSR_CLSRCH_WRK_UNITS_MAXIMUM$10"
DAY_FIELDS = {d: f"SSR_CLSRCH_WRK_{d}$chk$6"
              for d in ("MON", "TUES", "WED", "THURS", "FRI", "SAT", "SUN")}
EXPANSION_TIMEOUT = 45

_OVERFLOW_TEXT = "more than 50 classes"


def overflow(d: dict) -> bool:
    return (not d.get("courses")) and _OVERFLOW_TEXT in (d.get("notice") or "")


# ---------- normalisation into the frontend schema ----------
_COURSE_RE = re.compile(r"^([A-Z]+)\s+(\w+)\s+-\s+(.+)$")
_SECTION_RE = re.compile(r"^([A-Z0-9]+)-([A-Z]+)\((\d+)\)$")
# A meeting row may carry several weekdays at once ("TuTh", "MoWe", "MoWeFr");
# the frontend keys every slot by a single two-letter day, so one row expands
# to one meeting per day. "TBA" has no slot and yields no meeting.
_DAY = r"(?:Mo|Tu|We|Th|Fr|Sa|Su)"
_TIME_RE = re.compile(
    rf"^({_DAY}+)\s*(\d{{1,2}}):(\d{{2}})\s*(AM|PM)\s*-\s*"
    rf"(\d{{1,2}}):(\d{{2}})\s*(AM|PM)$", re.I)


def _hm(h: str, m: str, ampm: str) -> str:
    hh = int(h) % 12
    if ampm.upper() == "PM":
        hh += 12
    return f"{hh:02d}:{m}"


def parse_meetings(raw: str) -> list[dict]:
    """One SIS meeting row → one entry per weekday (the frontend's day model)."""
    m = _TIME_RE.match((raw or "").strip())
    if not m:
        return []
    days, h1, m1, p1, h2, m2, p2 = m.groups()
    labels = [days[i:i + 2].capitalize() for i in range(0, len(days), 2)]
    start, end = _hm(h1, m1, p1), _hm(h2, m2, p2)
    return [{"day": d, "start": start, "end": end, "raw": raw.strip()}
            for d in labels]


def normalise(courses: list[dict]) -> tuple[dict[str, dict], list[dict]]:
    """Course rows → {code: {code, subject, catalog, title, sections[]}} + oddities."""
    out: dict[str, dict] = {}
    odd: list[dict] = []
    for c in courses:
        cm = _COURSE_RE.match(c["course"])
        if not cm:
            odd.append({"kind": "course", "value": c["course"]})
            continue
        subject, catalog, title = cm.groups()
        code = f"{subject} {catalog}"
        entry = out.setdefault(code, {"code": code, "subject": subject,
                                      "catalog": catalog, "title": title.strip(),
                                      "sections": {}})
        for s in c.get("sections") or []:
            sm = _SECTION_RE.match(s["section"])
            if not sm:
                odd.append({"kind": "section", "value": s["section"]})
                continue
            sec, typ, num = sm.groups()
            meetings: list[dict] = []
            for t in s.get("times") or []:
                meetings.extend(parse_meetings(t))
            entry["sections"][num] = {
                "class_number": num,
                "section": sec,
                "type": typ,
                "meetings": meetings,
                "room": s.get("room"),
                "instructor": s.get("instructor"),
            }
    for e in out.values():
        e["sections"] = sorted(e["sections"].values(),
                               key=lambda s: s["class_number"])
    return out, odd



class Finder:
    """One live session, many queries. Reuses the entry form; refreshes on drift."""

    def __init__(self):
        self.sis = Sis()
        self.sis.ensure_session()
        self.queries = 0
        self.expansions = 0
        self._action = None
        self._fields = None
        self._base_html = None
        self._dirty = False
        self._refresh()

    # ---- plumbing ----
    def _refresh(self) -> None:
        self._base_html = self.sis.component_html("class_search")
        self._action, self._fields = extract_win0_form(self._base_html)
        self._dirty = False

    def ensure_form(self) -> None:
        """Re-snapshot the entry form (with re-login). Needed after every expansion:
        the expansion leaves the component on a per-course page, and a later
        search built from the stale snapshot silently drops the additional
        criteria (observed live: filters ignored until a fresh GET)."""
        for attempt in range(4):
            try:
                self._refresh()
                return
            except DeadSession:
                try:
                    self.sis._relogin()
                except BaseException:
                    pass
                time.sleep(1)
            except Exception:
                time.sleep(1.5 * (attempt + 1))

    def _post(self, fields: dict) -> dict:
        change = dict(self._fields)
        change.update({"ICAJAX": "1", "ICNAVTYPEDROPDOWN": "0",
                       "ICChanged": "1", "ICAction": "None",
                       OPEN: "Y", CAREER: "", TERMF: STRM})
        change.update(fields)
        step1 = self.sis.transport.post_ajax(self._action, change, timeout=30)
        step2 = dict(change)
        step2.update(parser.ic_state_fields(step1))
        step2["ICChanged"] = "-1"
        step2["ICAction"] = ACTION
        payload = self.sis.transport.post_ajax(self._action, step2, timeout=45)
        self.queries += 1
        parsed = parser.parse_class_search(payload)
        parsed["_payload"] = payload
        parsed["_fields"] = step2
        parsed["_action"] = self._action
        return parsed

    def search(self, subject=None, catalog=None, match=None, extra=None) -> dict:
        """One read-only Class Search. Returns the parsed page (+ payload for expansion)."""
        fields: dict[str, str] = {}
        if subject:
            fields[SUBJ] = subject
        if catalog is not None:
            fields[CAT] = str(catalog)
            fields[EXACT] = match or "E"
        if extra:
            fields.update(extra)
        last: Exception | None = None
        for attempt in range(5):
            try:
                if self._dirty:
                    self._refresh()
                return self._post(fields)
            except DeadSession as e:            # PeopleSoft session lasts minutes
                last = e
                time.sleep(1)
                try:
                    self.sis._relogin()
                except BaseException:
                    pass
                self._refresh()
            except (Exception, SystemExit) as e:  # network / stale component / login
                last = e
                time.sleep(1.5 * (attempt + 1))
                try:
                    self._refresh()
                except Exception:
                    pass
        raise last  # type: ignore[misc]

    # ---- "View All Sections" expansion (SIS renders only the first 3) ----
    def expand(self, courses: list[dict], d: dict) -> list[dict]:
        """Expand the given course rows in place (only those with a view-all action).

        The expansion payload is the full result page with the target course
        expanded; after each expansion the page's `$ICFieldNNN$` action names
        shift, so the current payload is re-parsed before every request.
        """
        targets = [c for c in courses if c.get("view_all_action")]
        if not targets:
            return courses
        payload = d.get("_payload") or ""
        if not payload:
            return courses
        did = False
        for course in targets:
            title = course["course"]
            try:
                fresh = parser.parse_class_search(payload)["courses"]
            except Exception:
                break
            target = next((x for x in fresh if x["course"] == title), None)
            action = (target or course).get("view_all_action")
            if not action:
                continue
            f2 = dict(d["_fields"])
            f2.update(parser.ic_state_fields(payload))
            f2["ICChanged"] = "-1"
            f2["ICAction"] = action
            try:
                payload = self.sis.transport.post_ajax(d["_action"], f2,
                                                       timeout=EXPANSION_TIMEOUT)
            except Exception:
                break
            parsed = parser.parse_class_search(payload)
            got = next((x for x in parsed["courses"] if x["course"] == title), None)
            if got and got.get("sections"):
                merged = list(got["sections"])
                if len(merged) >= len(course["sections"]):
                    course["sections"] = merged
                    course["view_all_action"] = None
                    course["sections_complete"] = True
                    self.expansions += 1
                    did = True
        if did:
            self._dirty = True
        return courses
