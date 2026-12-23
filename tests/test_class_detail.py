"""Unit tests for the read-only Class Detail reader/parser.

Every fixture below is a hand-written, minimal HTML snippet using only the
field ids observed on the live SIS Class Detail page. No real SIS HTML (and no
student name from a real page) is used; the name in the fixture is synthetic
and exists only to prove the parser never copies portal chrome into the data.
"""
from __future__ import annotations

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import sissearch as ss                    # noqa: E402

FAKE_NAME = "Test Student (TEST, Student)"


def detail_payload(*, header="AIE 3007 - L01\xa0\xa0 Machine Learning and Application",
                   page_key="CUHK(SZ) | 2026-27 Term 2 | Lecture",
                   class_nbr="2976", units="3 units",
                   components=(("Lecture", "Required"), ("Tutorial", "Required")),
                   requirements_html=None,
                   attributes="Medium of Instruction: English",
                   grading="Graded", mode="In Person",
                   dates="1/11/2027 - 5/14/2027",
                   description="A course description.",
                   wrap_cdata=False):
    parts = [
        "<!DOCTYPE html><html><body>",
        f'<div id="DERIVED_SSTSNAV_PERSON_NAME">{FAKE_NAME}</div>',
        f'<span id="DERIVED_CLSRCH_DESCR200">{header}</span>',
        f'<span id="DERIVED_CLSRCH_SSS_PAGE_KEYDESCR">{page_key}</span>',
        f'<span id="SSR_CLS_DTL_WRK_CLASS_NBR">{class_nbr}</span>',
        '<div id="SSR_CLS_DTL_WRK_GROUP1">Class Details</div>',
    ]
    if units is not None:
        parts.append(
            '<div id="win0divSSR_CLS_DTL_WRK_UNITS_RANGE">'
            f'<span id="SSR_CLS_DTL_WRK_UNITS_RANGE">{units}</span></div>')
    for index, (label, state) in enumerate(components):
        parts.append(
            f'<div id="win0divSSR_CLS_DTL_WRK_DESCR${index}">'
            f'<span id="SSR_CLS_DTL_WRK_DESCR${index}">{label}</span></div>')
        parts.append(
            f'<div id="win0divSSR_CLS_DTL_WRK_DESCRSHORT${index}">'
            f'<span id="SSR_CLS_DTL_WRK_DESCRSHORT${index}">{state}</span></div>')
    if requirements_html is not None:
        parts.append(
            '<div id="win0divSSR_CLS_DTL_WRK_SSR_REQUISITE_LONG">'
            f'<span id="SSR_CLS_DTL_WRK_SSR_REQUISITE_LONG">{requirements_html}</span></div>')
    if attributes is not None:
        parts.append(
            '<div id="win0divSSR_CLS_DTL_WRK_SSR_CRSE_ATTR_LONG">'
            f'<span id="SSR_CLS_DTL_WRK_SSR_CRSE_ATTR_LONG">{attributes}</span></div>')
    parts.extend([
        f'<span id="INSTRUCT_MODE_DESCR">{mode}</span>',
        f'<span id="GRADE_BASIS_TBL_DESCRFORMAL">{grading}</span>',
        f'<span id="SSR_CLS_DTL_WRK_SSR_DATE_LONG">{dates}</span>',
        f'<span id="DERIVED_CLSRCH_DESCRLONG">{description}</span>',
        "</body></html>",
    ])
    html = "".join(parts)
    if wrap_cdata:
        return ('<?xml version="1.0" encoding="utf-8" ?>'
                "<PAGE id='SSR_CLSRCH_DTL'><GENSCRIPT id='onloadScript'><![CDATA["
                + html + "]]></GENSCRIPT></PAGE>")
    return html


def _anchor(label: str, index: int) -> str:
    action = f"DERIVED_CLSRCH_SSR_CLASSNAME_LONG${index}"
    return (
        f'<div id="win0div{action}">'
        f'<span id="DERIVED_CLSRCH_SSR_CLASSNAME_LONG$span${index}" '
        f'class="PSHYPERLINK" title="View Details">'
        f'<a name="{action}" id="{action}" '
        f'href="javascript:submitAction_win0(document.win0,\'{action}\');" '
        f'class="PSHYPERLINK">{label}</a></span></div>')


def search_payload(labels: list[str], wrap_cdata: bool = True) -> str:
    anchors = "".join(_anchor(label, i) for i, label in enumerate(labels))
    view_all = ('<div id="win0div$ICField106$hviewall$0">'
                '<a id="$ICField106$hviewall$0" '
                'href="javascript:submitAction_win0(document.win0,'
                '\'$ICField106$hviewall$0\');">View All Sections</a></div>')
    html = f"<html><body>{anchors}{view_all}</body></html>"
    if wrap_cdata:
        return ('<?xml version="1.0" encoding="utf-8" ?>'
                "<PAGE id='SSR_CLSRCH_RSLT'><GENSCRIPT id='onloadScript'><![CDATA["
                + html + "]]></GENSCRIPT></PAGE>")
    return html


class ParseClassDetailTests(unittest.TestCase):
    def test_aie3007_target_and_prerequisite(self):
        """AIE 3007 type: target students + prerequisite, LEC & TUT both required."""
        payload = detail_payload(
            requirements_html=(
                "For Y2 SAI students.<br/>"
                "Prerequisite:(CSC1001 or CSC1003 or CSC1005 or AIE1001); "
                "(AIE1901 or AIE1902 or AIE1903)"))
        detail = ss.parse_class_detail(payload, fetched_at="2026-12-23")

        self.assertEqual(detail["units"], 3)
        self.assertEqual(detail["components"], [
            {"type": "LEC", "label": "Lecture", "required": True},
            {"type": "TUT", "label": "Tutorial", "required": True},
        ])
        self.assertEqual(detail["required_components"], ["LEC", "TUT"])
        self.assertEqual([r["kind"] for r in detail["requirements"]],
                         ["target_students", "prerequisite"])
        self.assertEqual(
            detail["requirements_text"],
            "For Y2 SAI students. / Prerequisite:(CSC1001 or CSC1003 or "
            "CSC1005 or AIE1001); (AIE1901 or AIE1902 or AIE1903)")
        self.assertEqual(detail["grading"], "Graded")
        self.assertEqual(detail["instruction_mode"], "In Person")
        self.assertEqual(detail["medium_of_instruction"], "English")
        self.assertEqual(detail["class_dates"], "01/11/2027 - 05/14/2027")
        self.assertEqual(detail["description"], "A course description.")
        self.assertEqual(detail["sample_section"], "L01-LEC(2976)")
        self.assertEqual(detail["source"], "sis-class-detail")
        self.assertEqual(detail["fetched_at"], "2026-12-23")
        self.assertNotIn("notes", detail)
        # Only whitelisted public fields: the synthetic portal name never leaks.
        self.assertNotIn("Test Student", json.dumps(detail, ensure_ascii=False))

    def test_mat1002_free_text_prerequisite_and_exclusion(self):
        """MAT 1002 type: requirement sentences without P-req/Exclusion labels."""
        payload = detail_payload(
            header="MAT 1002 - L01  Calculus II",
            class_nbr="1781",
            requirements_html=(
                "Students must take MAT1001 or MAT1010 or MAT1011 first.<br/>"
                "Students who have taken MAT1012 cannot take this course."))
        detail = ss.parse_class_detail(payload, fetched_at="2026-12-23")

        self.assertEqual([r["kind"] for r in detail["requirements"]],
                         ["prerequisite", "exclusion"])
        self.assertEqual(
            [r["text"] for r in detail["requirements"]],
            ["Students must take MAT1001 or MAT1010 or MAT1011 first.",
             "Students who have taken MAT1012 cannot take this course."])
        self.assertEqual(
            detail["requirements_text"],
            "Students must take MAT1001 or MAT1010 or MAT1011 first. / "
            "Students who have taken MAT1012 cannot take this course.")
        self.assertEqual(detail["sample_section"], "L01-LEC(1781)")

    def test_bim3001_corequisite(self):
        """BIM 3001 type: target students + P-req + C-req (C-req must be corequisite)."""
        payload = detail_payload(
            header="BIM 3001 - L01  Bioinformatics",
            class_nbr="1994",
            requirements_html=(
                "For BIFC; BIOL; BME; PHAM; CSE; DSBDT; EIE; ECE; MAT students.<br/>"
                "P-req: (CHM1001 or CHM1011 or BIO1008); "
                "(PHY1001 or PHY1011); (CSC1001 or CSC1003 or CSC1005)<br/>"
                "C-req: STA2001 or STA2003 or STA2001H or ECO2121"))
        detail = ss.parse_class_detail(payload, fetched_at="2026-12-23")

        self.assertEqual([r["kind"] for r in detail["requirements"]],
                         ["target_students", "prerequisite", "corequisite"])
        self.assertIn("C-req: STA2001", detail["requirements"][2]["text"])
        self.assertEqual(
            detail["requirements_text"].count(" / "), 2)
        self.assertEqual(detail["sample_section"], "L01-LEC(1994)")

    def test_course_without_requirements(self):
        payload = detail_payload(
            header="PHY 1001 - L01  Mechanics",
            class_nbr="1198", units=None,
            components=(("Lecture", "Required"),),
            requirements_html=None, attributes=None,
            description="Mechanics description.")
        detail = ss.parse_class_detail(payload, fetched_at="2026-12-23")

        self.assertEqual(detail["requirements"], [])
        self.assertEqual(detail["requirements_text"], "")
        self.assertIsNone(detail["units"])
        self.assertIsNone(detail["medium_of_instruction"])
        self.assertEqual(detail["required_components"], ["LEC"])
        self.assertEqual(detail["sample_section"], "L01-LEC(1198)")

    def test_multiple_components_and_decimal_units(self):
        payload = detail_payload(
            header="LAB 1001 - LAB1  Laboratory",
            class_nbr="2209", units="1.5 units",
            page_key="CUHK(SZ) | 2026-27 Term 2 | Laboratory",
            components=(("Laboratory", "Required"), ("Tutorial", "Optional")),
            requirements_html="For Year 1 Science students.")
        detail = ss.parse_class_detail(payload, fetched_at="2026-12-23")

        self.assertEqual(detail["units"], 1.5)
        self.assertEqual(detail["required_components"], ["LAB"])
        self.assertEqual(detail["components"][1], {
            "type": "TUT", "label": "Tutorial", "required": False})
        self.assertEqual(detail["sample_section"], "LAB1-LAB(2209)")
        self.assertEqual(detail["requirements"][0]["kind"], "target_students")

    def test_unmapped_component_keeps_label_and_notes(self):
        payload = detail_payload(
            components=(("Focused Study", "Required"), ("Lecture", "Optional")))
        detail = ss.parse_class_detail(payload, fetched_at="2026-12-23")

        self.assertEqual(detail["components"], [
            {"type": "Focused Study", "label": "Focused Study", "required": True},
            {"type": "LEC", "label": "Lecture", "required": False},
        ])
        # Never invent a code for the unmapped label, and do not claim it in
        # required_components either.
        self.assertEqual(detail["required_components"], [])
        self.assertEqual(detail["notes"], [
            "component label 'Focused Study' has no known type code; label kept"])

    def test_unknown_requirement_line_is_kept_as_other(self):
        payload = detail_payload(requirements_html=(
            "Students may repeat this course for credit.<br/>"
            "C-req: STA2001<br/>"
            "This course is offered in English."))
        detail = ss.parse_class_detail(payload, fetched_at="2026-12-23")

        self.assertEqual([r["kind"] for r in detail["requirements"]],
                         ["other", "corequisite", "other"])
        self.assertEqual(detail["requirements"][0]["text"],
                         "Students may repeat this course for credit.")
        self.assertEqual(detail["requirements"][2]["text"],
                         "This course is offered in English.")
        self.assertEqual(
            detail["requirements_text"],
            "Students may repeat this course for credit. / C-req: STA2001 / "
            "This course is offered in English.")

    def test_cdata_wrapped_payload(self):
        payload = detail_payload(requirements_html="For Y2 SAI students.",
                                 wrap_cdata=True)
        detail = ss.parse_class_detail(payload, fetched_at="2026-12-23")
        self.assertEqual(detail["components"][0]["type"], "LEC")
        self.assertEqual(detail["requirements"][0]["kind"], "target_students")
        self.assertEqual(detail["sample_section"], "L01-LEC(2976)")

    def test_explicit_sample_section_is_used(self):
        detail = ss.parse_class_detail(detail_payload(), sample_section="L02-LEC(9999)",
                                       fetched_at="2026-12-23")
        self.assertEqual(detail["sample_section"], "L02-LEC(9999)")

    def test_detail_identity_header(self):
        self.assertEqual(
            ss.detail_identity(detail_payload(header="AIE 3007 - L01\xa0\xa0 "
                                              "Machine Learning and Application",
                                              class_nbr="2976")),
            {"code": "AIE 3007", "section": "L01", "class_number": "2976"})

    def test_rejects_warning_page(self):
        payload = ("<?xml version='1.0' encoding='utf-8' ?>"
                   "<PAGE id='SSR_SS_WARNING'><GENSCRIPT id='script'><![CDATA["
                   "more than 50 classes" "]]></GENSCRIPT></PAGE>")
        with self.assertRaises(ss.DetailParseError):
            ss.parse_class_detail(payload)

    def test_rejects_non_detail_html(self):
        with self.assertRaises(ss.DetailParseError):
            ss.parse_class_detail("<html><body>nothing here</body></html>")
        with self.assertRaises(ss.DetailParseError):
            ss.parse_class_detail("")


class DetailActionTests(unittest.TestCase):
    def test_parse_detail_actions_round_trip(self):
        payload = search_payload(
            ["L01-LEC(2976)", "T01-TUT(2977)", "T02-TUT(2978)"])
        actions = ss.parse_detail_actions(payload)
        self.assertEqual(actions, {
            "L01-LEC(2976)": "DERIVED_CLSRCH_SSR_CLASSNAME_LONG$0",
            "T01-TUT(2977)": "DERIVED_CLSRCH_SSR_CLASSNAME_LONG$1",
            "T02-TUT(2978)": "DERIVED_CLSRCH_SSR_CLASSNAME_LONG$2",
        })

    def test_view_all_link_is_not_a_detail_action(self):
        actions = ss.parse_detail_actions(search_payload(["L01-LEC(2976)"]))
        self.assertNotIn("View All Sections", actions)
        self.assertEqual(set(actions), {"L01-LEC(2976)"})

    def test_pick_prefers_exact_label(self):
        actions = ss.parse_detail_actions(search_payload(
            ["L01-LEC(2976)", "T01-TUT(2977)"]))
        pick = ss.pick_detail_action(actions, label="T01-TUT(2977)",
                                     section="L01", type="LEC",
                                     class_number="2976")
        self.assertEqual(pick["label"], "T01-TUT(2977)")
        self.assertEqual(pick["matched"], "exact")

    def test_pick_survives_refreshed_class_number(self):
        actions = ss.parse_detail_actions(search_payload(
            ["L01-LEC(2976)", "T01-TUT(2977)"]))
        pick = ss.pick_detail_action(actions, label="L01-LEC(2542)",
                                     section="L01", type="LEC",
                                     class_number="2542")
        self.assertEqual(pick["label"], "L01-LEC(2976)")
        self.assertEqual(pick["matched"], "section_type")

    def test_pick_falls_back_to_type_then_first(self):
        actions = ss.parse_detail_actions(search_payload(
            ["T01-TUT(2977)", "L02-LEC(2979)"]))
        pick = ss.pick_detail_action(actions, section="L01", type="LEC")
        self.assertEqual(pick["label"], "L02-LEC(2979)")
        self.assertEqual(pick["matched"], "type")
        only_tuts = ss.parse_detail_actions(search_payload(["T01-TUT(2977)"]))
        pick = ss.pick_detail_action(only_tuts, section="L01", type="LEC")
        self.assertEqual(pick["label"], "T01-TUT(2977)")
        self.assertEqual(pick["matched"], "any")
        pick = ss.pick_detail_action(only_tuts)
        self.assertEqual(pick["matched"], "any")
        self.assertIsNone(ss.pick_detail_action({}, section="L01", type="LEC"))

    def test_detail_only_accepts_view_details_action(self):
        finder = ss.Finder.__new__(ss.Finder)
        with self.assertRaises(ValueError):
            finder.detail({}, "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH")
        with self.assertRaises(ValueError):
            finder.detail({}, "CLASS_SRCH_WRK2_SSR_PB_ADD")
        with self.assertRaises(ValueError):
            finder.detail({}, "DERIVED_CLSRCH_SSR_CLASSNAME_LONG$0")

    def test_detail_posts_current_payload_state(self):
        class FakeTransport:
            def __init__(self):
                self.calls = []

            def post_ajax(self, action, fields, timeout=None):
                self.calls.append((action, dict(fields), timeout))
                return "synthetic-detail-response"

        class FakeSis:
            transport = FakeTransport()

        finder = ss.Finder.__new__(ss.Finder)
        finder.sis = FakeSis()
        finder._dirty = False
        finder.details = 0
        d = {
            "_payload": "<script>oDoc.win0.ICStateNum.value=42;"
                        "oDoc.win0.ICResubmit.value=1;</script>",
            "_fields": {"ICStateNum": "7", "ICSID": "sid-1", "TERM": "2620"},
            "_action": "/psp/csprd/EMPLOYEE/HRMS/c/SA_LEARNER_SERVICES.CLASS_SEARCH.GBL",
        }
        result = finder.detail(d, "DERIVED_CLSRCH_SSR_CLASSNAME_LONG$2")
        self.assertEqual(result, "synthetic-detail-response")
        self.assertEqual(finder.details, 1)
        self.assertTrue(finder._dirty)
        action_url, fields, timeout = finder.sis.transport.calls[0]
        self.assertEqual(action_url, d["_action"])
        self.assertEqual(fields["ICAction"], "DERIVED_CLSRCH_SSR_CLASSNAME_LONG$2")
        self.assertEqual(fields["ICStateNum"], "42")          # current payload wins
        self.assertEqual(fields["ICResubmit"], "1")
        self.assertEqual(fields["ICSID"], "sid-1")
        self.assertEqual(fields["ICChanged"], "-1")
        self.assertEqual(fields["TERM"], "2620")
        self.assertEqual(timeout, ss.DETAIL_TIMEOUT)


class RequirementKindTests(unittest.TestCase):
    def test_kinds(self):
        cases = {
            "For Y2 SAI students.": "target_students",
            "For BIFC; BIOL; BME; PHAM; CSE; DSBDT; EIE; ECE; MAT students.":
                "target_students",
            "Prerequisite:(CSC1001 or CSC1003)": "prerequisite",
            "P-req: (CHM1001 or CHM1011)": "prerequisite",
            "Pre-req: (CHM1001 or CHM1011)": "prerequisite",
            "Pre-requisite: CSC1001": "prerequisite",
            "Students must take MAT1001 or MAT1010 first.": "prerequisite",
            "Students must have taken MAT1001 before taking this course.":
                "prerequisite",
            "C-req: STA2001 or STA2003": "corequisite",
            "Co-requisite: STA2001": "corequisite",
            "Students must take MAT1001 concurrently with this course.":
                "corequisite",
            "Exclusion: MAT1012": "exclusion",
            "Students who have taken MAT1012 cannot take this course.": "exclusion",
            "This course is not allowed to be taken twice.": "exclusion",
            "Repeatable for credit.": "other",
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                self.assertEqual(ss.classify_requirement(line), expected)


if __name__ == "__main__":
    unittest.main()
