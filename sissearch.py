#!/usr/bin/env python3
"""Read-only SIS Class Search helpers for the BetterSISSearch data build.

Wraps the connector's two-step AJAX Class Search flow and *extends* it with the
"Additional Search Criteria" panel (component / units / campus / location /
instruction mode / day), because a single course such as MAT 1002 can carry
more than 50 sections and then even `catalog = 1002` alone is refused by SIS.

Also reads a section's Class Detail page (the result-row `View Details` link,
action `DERIVED_CLSRCH_SSR_CLASSNAME_LONG$N`) and parses it into the static
course-detail schema. Nothing here writes to SIS: only the change-event, the
search button, the "View All Sections" expansion and the View Details query
are ever posted (all read-only queries).
"""
from __future__ import annotations

import re
import sys
import time

sys.path.insert(0, "/home/april/repo/connectors/cuhksz-cli")

from bs4 import BeautifulSoup                             # noqa: E402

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


# ---------- Class Detail (read-only "View Details" query) ----------
# Live structure verified 2026-12-23. A section row on the result page is an
# anchor whose action is `DERIVED_CLSRCH_SSR_CLASSNAME_LONG$N` (N = row index
# *on that result page*, so it must always be read from the current payload).
# Posting it with the current payload's component state returns
# `<PAGE id='SSR_CLSRCH_DTL'>` with the fields parsed below. The detail page
# carries the signed-in student's name in the portal chrome, so only the
# whitelisted, public course fields are ever extracted — never raw HTML.
DETAIL_ACTION_RE = re.compile(r"^DERIVED_CLSRCH_SSR_CLASSNAME_LONG\$\d+$")
DETAIL_TIMEOUT = 60
_CDATA_RE = re.compile(r"<!\[CDATA\[(.*?)\]\]>", re.S)
_SECTION_LABEL_RE = re.compile(r"^([A-Z0-9]+)-([A-Z]+)\((\d+)\)$")
_DETAIL_COMPONENT_ID = re.compile(r"^SSR_CLS_DTL_WRK_DESCR\$(\d+)$")
_DETAIL_COMPONENT_STATE_ID = "SSR_CLS_DTL_WRK_DESCRSHORT${}"

# Component *labels* shown on the detail page → the type codes Class Search
# section rows use. Every entry below was observed live on 2026-12-23
# (Lecture/Tutorial, Laboratory, Supervision, Practicum, Research,
# Independent Study, Examination, Thesis Research) and matched to the
# corresponding section type code. A label without an entry is not guessed:
# the parser keeps the label and records a note.
COMPONENT_TYPE_BY_LABEL = {
    "lecture": "LEC",
    "tutorial": "TUT",
    "laboratory": "LAB",
    "supervision": "SUP",
    "practicum": "PRA",
    "research": "RSC",
    "independent study": "IND",
    "examination": "EXM",
    "thesis research": "THE",
}


class DetailParseError(ValueError):
    """The response is not a usable Class Detail page."""


def _payload_html(payload: str) -> str:
    """HTML inside a PeopleSoft AJAX response (CDATA blocks concatenated)."""
    blocks = _CDATA_RE.findall(payload or "")
    return "".join(blocks) if blocks else (payload or "")


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").replace("\xa0", " ")).strip()


def _label_parts(label: str) -> tuple[str, str, str] | None:
    m = _SECTION_LABEL_RE.match(label or "")
    return m.groups() if m else None


def parse_detail_actions(payload: str) -> dict[str, str]:
    """{section label: detail action} for the section rows in a search payload.

    Only the read-only `View Details` link is collected. It lives on an anchor
    whose own name/id is `DERIVED_CLSRCH_SSR_CLASSNAME_LONG$N` (or whose
    href/onclick calls `submitAction_win0` with it), and whose text is the
    section label such as `L01-LEC(2976)`. Enclosing DIV/SPAN ids carry a
    prefix/suffix and are deliberately not used.
    """
    if not payload:
        return {}
    soup = BeautifulSoup(_payload_html(payload), "html.parser")
    out: dict[str, str] = {}
    for a in soup.find_all("a"):
        action = None
        for attr in ("name", "id"):
            value = (a.get(attr) or "").strip()
            if DETAIL_ACTION_RE.match(value):
                action = value
                break
        if action is None:
            for attr in ("href", "onclick"):
                m = re.search(
                    r"'(DERIVED_CLSRCH_SSR_CLASSNAME_LONG\$\d+)'",
                    a.get(attr) or "")
                if m:
                    action = m.group(1)
                    break
        if action is None:
            continue
        label = _clean_text(a.get_text(" ", strip=True))
        if _label_parts(label):
            out.setdefault(label, action)
    return out


def pick_detail_action(actions: dict[str, str], *, label: str | None = None,
                       section: str | None = None, type: str | None = None,
                       class_number: str | None = None) -> dict | None:
    """Choose one row from `parse_detail_actions` output for a stored section.

    Matching order: exact label, same section+type (class numbers change
    between snapshots), same class number, requested (default `LEC`) type, then
    the first row. The returned `matched` value records which rule fired, so a
    fallback is visible rather than silently treated as the representative.
    """
    if not actions:
        return None

    def row(label_: str, matched: str) -> dict | None:
        parts = _label_parts(label_)
        if not parts:
            return None
        return {"action": actions[label_], "label": label_, "section": parts[0],
                "type": parts[1], "class_number": parts[2], "matched": matched}

    if label and label in actions:
        return row(label, "exact")
    for cand in actions:
        parts = _label_parts(cand)
        if parts and section and type and parts[0] == section and parts[1] == type:
            return row(cand, "section_type")
    for cand in actions:
        parts = _label_parts(cand)
        if parts and class_number and parts[2] == str(class_number):
            return row(cand, "class_number")
    wanted = (type or "LEC").upper()
    for cand in actions:
        parts = _label_parts(cand)
        if parts and parts[1].upper() == wanted:
            return row(cand, "type")
    for cand in actions:
        picked = row(cand, "any")
        if picked:
            return picked
    return None


def classify_requirement(line: str) -> str:
    """Display kind for one original Enrollment Requirements line.

    Display-only helper: callers keep every line whatever this returns, and a
    line that cannot be classified with confidence lands in "other".
    """
    t = line.lower()
    if (re.search(r"\b(?:co-?requisites?|corequisites?|co-?reqs?|c-?reqs?)\b", t)
            or "concurrent" in t or "at the same time" in t):
        return "corequisite"
    if (re.search(r"\b(?:pre-?requisites?|prerequisites?|pre-?reqs?|p-?reqs?)\b", t)
            or re.search(r"\bmust\b.*\b(?:take|taken|complete)\b.*\b(?:first|before)\b",
                         t, re.S)):
        return "prerequisite"
    if (re.search(r"\b(?:exclusions?|excluded)\b", t)
            or re.search(r"\b(?:cannot|can't|may not|not allowed to)\b.*\b(?:tak(?:e|en)|enrol\w*|enroll\w*)",
                         t, re.S)):
        return "exclusion"
    if (re.search(r"\bfor\b.*\bstudents?\b", t)
            or re.search(r"\bopen (?:only )?to\b", t)
            or re.search(r"\bonly for\b", t)):
        return "target_students"
    return "other"


def _id_text(soup: BeautifulSoup, element_id: str) -> str | None:
    el = soup.find(id=element_id)
    if el is None:
        return None
    return _clean_text(el.get_text(" ", strip=True)) or None


def _html_lines(el) -> list[str]:
    """Text lines of a rich-text field, split on the page's `<br>` boundaries."""
    if el is None:
        return []
    fragment = re.sub(r"<br\s*/?>", "\n", el.decode_contents(), flags=re.I)
    fragment = re.sub(r"</(?:div|p|li)\s*>", "\n", fragment, flags=re.I)
    lines: list[str] = []
    for raw in BeautifulSoup(fragment, "html.parser").get_text().splitlines():
        line = _clean_text(raw)
        if line:
            lines.append(line)
    return lines


def _parse_units(text: str | None) -> int | float | None:
    m = re.search(r"\d+(?:\.\d+)?", text or "")
    if not m:
        return None
    value = float(m.group(0))
    return int(value) if value.is_integer() else value


def _normalise_class_dates(text: str | None) -> str | None:
    """`1/11/2027 - 5/14/2027` → `01/11/2027 - 05/14/2027` (schema example form).

    The Dates field is rendered by SIS without leading zeros; the schema fixes
    the padded `MM/DD/YYYY - MM/DD/YYYY` display form. Unrecognised shapes are
    passed through unchanged.
    """
    if not text:
        return text
    return re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b",
                  lambda m: f"{int(m.group(1)):02d}/{int(m.group(2)):02d}/{m.group(3)}",
                  text)


def _sample_section_from_page(soup: BeautifulSoup) -> str | None:
    """Rebuild `L01-LEC(2976)` from the detail page itself (caller may override)."""
    header = _id_text(soup, "DERIVED_CLSRCH_DESCR200") or ""
    m = re.match(r"^.+?\s+-\s+(\S+)", header)
    section = m.group(1) if m else None
    class_number = _id_text(soup, "SSR_CLS_DTL_WRK_CLASS_NBR")
    page_key = _id_text(soup, "DERIVED_CLSRCH_SSS_PAGE_KEYDESCR") or ""
    component_label = page_key.split("|")[-1].strip() if "|" in page_key else ""
    code = COMPONENT_TYPE_BY_LABEL.get(component_label.lower())
    if section and class_number and code:
        return f"{section}-{code}({class_number})"
    return None


def detail_identity(payload: str) -> dict:
    """Course code / section / class number advertised by a detail page header.

    Used only to check that a posted row action returned the section we meant
    to open (the action index is page-relative). Missing fields come back None;
    callers should skip the check rather than guess.
    """
    soup = BeautifulSoup(_payload_html(payload), "html.parser")
    header = _id_text(soup, "DERIVED_CLSRCH_DESCR200") or ""
    m = re.match(r"^(.+?)\s+-\s+(\S+)", header)
    return {
        "code": _clean_text(m.group(1)) if m else None,
        "section": m.group(2) if m else None,
        "class_number": _id_text(soup, "SSR_CLS_DTL_WRK_CLASS_NBR"),
    }


def parse_class_detail(payload: str, *, sample_section: str | None = None,
                       fetched_at: str | None = None) -> dict:
    """Parse one Class Detail response into the shared `course['detail']` schema.

    Only whitelisted public course fields are read; the student name and other
    portal chrome on the page are never included. Requirements lines are kept
    verbatim (after whitespace normalisation) and only classified for display.
    A component label without a known type code is kept as its label and noted.
    """
    if not payload:
        raise DetailParseError("empty Class Detail response")
    if re.search(r"<PAGE\s+id=['\"]SSR_SS_WARNING['\"]", payload, re.I):
        raise DetailParseError("SIS returned a warning page instead of Class Detail")
    soup = BeautifulSoup(_payload_html(payload), "html.parser")
    markers = ("SSR_CLS_DTL_WRK_CLASS_NBR", "DERIVED_CLSRCH_DESCR200",
               "SSR_CLS_DTL_WRK_GROUP1", "DERIVED_CLSRCH_SSS_PAGE_KEYDESCR")
    if not any(soup.find(id=marker) for marker in markers):
        raise DetailParseError("Class Detail fields not found in response")

    notes: list[str] = []
    components: list[dict] = []
    required_components: list[str] = []
    indexes = sorted({int(m.group(1)) for el in soup.find_all(True)
                      if (m := _DETAIL_COMPONENT_ID.match(el.get("id") or ""))})
    for index in indexes:
        label = _id_text(soup, f"SSR_CLS_DTL_WRK_DESCR${index}")
        if not label:
            continue
        state = _id_text(soup, _DETAIL_COMPONENT_STATE_ID.format(index)) or ""
        required = state.strip().lower() == "required"
        code = COMPONENT_TYPE_BY_LABEL.get(label.lower())
        if code is None:
            notes.append(f"component label {label!r} has no known type code; label kept")
            code = label
        else:
            if required and code not in required_components:
                required_components.append(code)
        components.append({"type": code, "label": label, "required": required})

    req_lines = _html_lines(soup.find(id="SSR_CLS_DTL_WRK_SSR_REQUISITE_LONG"))
    requirements = [{"kind": classify_requirement(line), "text": line}
                    for line in req_lines]

    attrs = _html_lines(soup.find(id="SSR_CLS_DTL_WRK_SSR_CRSE_ATTR_LONG"))
    medium = None
    for line in attrs:
        m = re.match(r"medium of instruction\s*:\s*(.+)$", line, re.I)
        if m:
            medium = _clean_text(m.group(1))
            break

    detail = {
        "units": _parse_units(_id_text(soup, "SSR_CLS_DTL_WRK_UNITS_RANGE")),
        "components": components,
        "required_components": required_components,
        "requirements": requirements,
        "requirements_text": " / ".join(req_lines),
        "grading": _id_text(soup, "GRADE_BASIS_TBL_DESCRFORMAL"),
        "instruction_mode": _id_text(soup, "INSTRUCT_MODE_DESCR"),
        "medium_of_instruction": medium,
        "class_dates": _normalise_class_dates(
            _id_text(soup, "SSR_CLS_DTL_WRK_SSR_DATE_LONG")),
        "description": _id_text(soup, "DERIVED_CLSRCH_DESCRLONG"),
        "sample_section": sample_section or _sample_section_from_page(soup),
        "source": "sis-class-detail",
        "fetched_at": fetched_at or time.strftime("%Y-%m-%d"),
    }
    if notes:
        detail["notes"] = list(dict.fromkeys(notes))
    return detail


class Finder:
    """One live session, many queries. Reuses the entry form; refreshes on drift."""

    def __init__(self):
        self.sis = Sis()
        self.sis.ensure_session()
        self.queries = 0
        self.expansions = 0
        self.details = 0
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
        # Keep the latest payload: later rows' detail actions and IC state must
        # be read from the page that actually holds the expanded sections.
        d["_payload"] = payload
        return courses

    # ---- Class Detail (read-only) ----
    def detail(self, d: dict, action: str) -> str:
        """Fetch one section's Class Detail page; returns the raw response.

        `d` is the parsed search result returned by `search` (its `_payload`,
        `_fields` and `_action` describe the live result page). `action` must be
        the read-only `View Details` row action `DERIVED_CLSRCH_SSR_CLASSNAME_LONG$N`;
        anything else is refused. The current payload's component state
        (`ICStateNum` / `ICSID` / `ICResubmit`) is copied back, as in `expand`.
        The response is transient: callers parse it and never store the HTML.
        """
        if not DETAIL_ACTION_RE.match(action or ""):
            raise ValueError(f"refusing non-detail action: {action!r}")
        payload = d.get("_payload") or ""
        fields = d.get("_fields")
        action_url = d.get("_action")
        if not (payload and fields and action_url):
            raise ValueError("search result carries no live payload to derive detail state from")
        f2 = dict(fields)
        f2.update(parser.ic_state_fields(payload))
        f2["ICChanged"] = "-1"
        f2["ICAction"] = action
        # The detail page replaces the result page state; force the next search
        # to re-snapshot the form even when this POST raises.
        self._dirty = True
        resp = self.sis.transport.post_ajax(action_url, f2, timeout=DETAIL_TIMEOUT)
        self.details += 1
        return resp
