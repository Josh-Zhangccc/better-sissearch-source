#!/usr/bin/env python3
"""Per-course check of the components that the day split had to handle.

A component such as ENG-LEC overflows on its own, but a *single course* inside
it almost never does, so `catalog = <number>` + component is an independent,
exact way to confirm that the day-partitioned collection lost nothing.
"""
from __future__ import annotations

import json
import sys

sys.path.insert(0, "/home/april/repo/projects/better-sissearch")
import sissearch as ss        # noqa: E402

CASES = [("ENG", "LEC"), ("MAT", "TUT"), ("MED", "TUT"),
         ("MUS", "LEC"), ("PED", "LEC"), ("PHY", "LEC")]


def num_of(section: str) -> str:
    return section.split("(")[-1].rstrip(")")


def main() -> int:
    data = json.load(open("data/courses.json", encoding="utf-8"))
    by_sub: dict[str, list[dict]] = {}
    for c in data["courses"]:
        by_sub.setdefault(c["subject"], []).append(c)
    f = ss.Finder()
    bad = []
    for sub, comp in CASES:
        checked = unverifiable = missing_total = extra_total = 0
        for c in by_sub.get(sub, []):
            want = {s["class_number"] for s in c["sections"] if s["type"] == comp}
            if not want:
                continue
            d = f.search(sub, c["catalog"], "E", {ss.COMP: comp})
            if ss.overflow(d):
                unverifiable += 1
                print(f"  {sub} {c['code']} {comp}: overflow even alone", flush=True)
                continue
            d["courses"] = f.expand(d["courses"], d)
            got = {num_of(s["section"]) for x in d["courses"] for s in x["sections"]}
            checked += 1
            miss, extra = want - got, got - want
            missing_total += len(miss)
            extra_total += len(extra)
            if miss or extra:
                bad.append({"subject": sub, "code": c["code"], "component": comp,
                            "missing": sorted(miss), "extra": sorted(extra)})
                print(f"  {sub} {c['code']} {comp}: missing={sorted(miss)} extra={sorted(extra)}", flush=True)
            f.ensure_form()
        print(f"{sub}-{comp}: courses_checked={checked} unverifiable={unverifiable} "
              f"missing={missing_total} extra={extra_total}", flush=True)
    json.dump(bad, open("/tmp/verify2_bad.json", "w"), indent=1)
    print("queries:", f.queries, "| mismatched courses:", len(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
