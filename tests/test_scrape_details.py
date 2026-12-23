"""Offline tests for scrape_details.py helpers and the cached-only merge path.

Nothing here touches SIS or the real data directory: the CLI test pre-populates
the parsed-detail cache so the lazy Finder is never created.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import scrape_details as sd              # noqa: E402
import sissearch as ss                   # noqa: E402


def sample_detail(section="L01-LEC(2976)"):
    return {
        "units": 3,
        "components": [{"type": "LEC", "label": "Lecture", "required": True}],
        "required_components": ["LEC"],
        "requirements": [],
        "requirements_text": "",
        "grading": "Graded",
        "instruction_mode": "In Person",
        "medium_of_instruction": "English",
        "class_dates": "01/11/2027 - 05/14/2027",
        "description": "A course.",
        "sample_section": section,
        "source": "sis-class-detail",
        "fetched_at": "2026-12-23",
    }


class SelectionTests(unittest.TestCase):
    def test_representative_prefers_lec_else_first(self):
        sections = [
            {"section": "T01", "type": "TUT", "class_number": "1"},
            {"section": "L01", "type": "LEC", "class_number": "2"},
        ]
        self.assertEqual(sd.pick_representative(sections)["section"], "L01")
        only_tut = [{"section": "T01", "type": "TUT", "class_number": "1"}]
        self.assertEqual(sd.pick_representative(only_tut)["section"], "T01")
        self.assertIsNone(sd.pick_representative([]))

    def test_select_courses_filters_and_slices(self):
        courses = [
            {"code": "AIE 3007", "subject": "AIE"},
            {"code": "MAT 1002", "subject": "MAT"},
            {"code": "MAT 1003", "subject": "MAT"},
        ]
        self.assertEqual([c["code"] for c in sd._select_courses(
            courses, ["mat"], None, 0, None)], ["MAT 1002", "MAT 1003"])
        self.assertEqual([c["code"] for c in sd._select_courses(
            courses, None, ["aie3007"], 0, None)], ["AIE 3007"])
        self.assertEqual([c["code"] for c in sd._select_courses(
            courses, ["MAT"], None, 1, 1)], ["MAT 1003"])
        self.assertEqual(sd._select_courses(courses, None, None, 0, 0), [])

    def test_search_variants_order(self):
        rep = {"type": "LEC",
               "meetings": [{"day": "Mo", "start": "08:30", "end": "09:50"}]}
        variants = list(sd._search_variants(rep))
        self.assertEqual(variants[0], ({}, "plain"))
        self.assertEqual(variants[1], ({ss.COMP: "LEC"}, "component=LEC"))
        self.assertEqual(variants[2], (
            {ss.COMP: "LEC", ss.DAYS_OP: "J", ss.DAY_FIELDS["MON"]: "Y"},
            "component=LEC+day"))
        self.assertTrue(variants[3][1].startswith("component=LEC+units["))
        # No component: only the plain query.
        self.assertEqual(list(sd._search_variants({"type": ""})), [({}, "plain")])


def _action_payload(labels: list[str]) -> str:
    anchors = "".join(
        f'<a name="DERIVED_CLSRCH_SSR_CLASSNAME_LONG${i}" '
        f'href="javascript:submitAction_win0(document.win0,'
        f'\'DERIVED_CLSRCH_SSR_CLASSNAME_LONG${i}\');">{label}</a>'
        for i, label in enumerate(labels))
    return f"<html><body>{anchors}</body></html>"


class LocateSectionTests(unittest.TestCase):
    class FakeFinder:
        """One-course result page whose first view only shows a TUT row."""

        def __init__(self, initial_labels, expanded_labels=None):
            self.initial_labels = initial_labels
            self.expanded_labels = expanded_labels
            self.expanded = False

        def search(self, subject=None, catalog=None, match=None, extra=None):
            labels = (self.expanded_labels if self.expanded and self.expanded_labels
                      else self.initial_labels)
            row = {"course": "TEST 1001 - Test Course",
                   "view_all_action": ("$ICField1$hviewall$0"
                                       if self.expanded_labels and not self.expanded
                                       else None),
                   "sections": []}
            return {"courses": [row], "_payload": _action_payload(labels)}

        def expand(self, courses, d):
            self.expanded = True
            d["_payload"] = _action_payload(self.expanded_labels)
            return courses

    def test_expands_when_only_a_non_representative_component_is_visible(self):
        finder = self.FakeFinder(["T01-TUT(1)"], ["T01-TUT(1)", "L01-LEC(2)"])
        course = {"code": "TEST 1001", "subject": "TEST", "catalog": "1001"}
        rep = {"section": "L01", "type": "LEC", "class_number": "2"}
        _d, pick, variant = sd.locate_section(finder, course, rep)
        self.assertTrue(finder.expanded)
        self.assertEqual(pick["label"], "L01-LEC(2)")
        self.assertEqual(pick["matched"], "exact")
        self.assertEqual(variant, "plain")

    def test_does_not_expand_when_representative_is_visible(self):
        finder = self.FakeFinder(["L01-LEC(2)", "T01-TUT(1)"])
        course = {"code": "TEST 1001", "subject": "TEST", "catalog": "1001"}
        rep = {"section": "L01", "type": "LEC", "class_number": "2"}
        _d, pick, _variant = sd.locate_section(finder, course, rep)
        self.assertFalse(finder.expanded)
        self.assertEqual(pick["label"], "L01-LEC(2)")


class CacheTests(unittest.TestCase):
    def test_cache_roundtrip_stores_parsed_data_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            detail = sample_detail()
            sd.save_cache(tmp, "AIE 3007", detail)
            path = sd.cache_path(tmp, "AIE 3007")
            self.assertTrue(os.path.basename(path).endswith(".json"))
            with open(path, encoding="utf-8") as fh:
                raw = fh.read()
            self.assertNotIn("<", raw)                 # no HTML survives in the cache
            self.assertEqual(sd.load_cache(tmp, "AIE 3007"), detail)
            self.assertIsNone(sd.load_cache(tmp, "MAT 1002"))

    def test_cache_rejects_non_detail_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = sd.cache_path(tmp, "AIE 3007")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"html": "<html>not a detail</html>"}, fh)
            self.assertIsNone(sd.load_cache(tmp, "AIE 3007"))


class CachedMergeTests(unittest.TestCase):
    def test_cached_only_merge_writes_detail_and_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            courses_path = os.path.join(tmp, "courses.json")
            out_path = os.path.join(tmp, "out.json")
            cache_dir = os.path.join(tmp, "detail_parts")
            data = {
                "term": "2026-27 Term 2",
                "snapshot_date": "2026-12-23",
                "count": 1,
                "courses": [{
                    "code": "AIE 3007", "subject": "AIE", "catalog": "3007",
                    "title": "Machine Learning and Application",
                    "sections": [{"section": "L01", "type": "LEC",
                                  "class_number": "2976"}],
                }],
                "subjects": ["AIE"],
            }
            with open(courses_path, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            sd.save_cache(cache_dir, "AIE 3007", sample_detail())

            with contextlib.redirect_stdout(io.StringIO()):
                rc = sd.main(["--courses", courses_path, "--out", out_path,
                              "--cache-dir", cache_dir])
            self.assertEqual(rc, 0)
            with open(out_path, encoding="utf-8") as fh:
                out = json.load(fh)
            self.assertEqual(out["courses"][0]["detail"], sample_detail())
            self.assertEqual(out["snapshot_date"], "2026-12-23")
            self.assertEqual(out["detail_meta"], {
                "source": "sis-class-detail",
                "fetched_at": out["detail_meta"]["fetched_at"],
                "courses_total": 1,
                "courses_with_detail": 1,
                "notes": [],
            })
            self.assertNotIn("detail", data["courses"][0])   # input dict untouched

    def test_no_write_leaves_output_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            courses_path = os.path.join(tmp, "courses.json")
            out_path = os.path.join(tmp, "out.json")
            cache_dir = os.path.join(tmp, "detail_parts")
            data = {"courses": [{
                "code": "AIE 3007", "subject": "AIE", "catalog": "3007",
                "sections": [{"section": "L01", "type": "LEC",
                              "class_number": "2976"}],
            }]}
            with open(courses_path, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            sd.save_cache(cache_dir, "AIE 3007", sample_detail())
            with contextlib.redirect_stdout(io.StringIO()):
                rc = sd.main(["--courses", courses_path, "--out", out_path,
                              "--cache-dir", cache_dir, "--no-write"])
            self.assertEqual(rc, 0)
            self.assertFalse(os.path.exists(out_path))
            with open(courses_path, encoding="utf-8") as fh:
                self.assertNotIn("detail", json.load(fh)["courses"][0])


if __name__ == "__main__":
    unittest.main()
