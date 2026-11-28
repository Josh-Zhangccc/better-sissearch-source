#!/usr/bin/env python3
"""Independent completeness check for the subjects that needed bucketing.

For each multi-query subject, every class belongs to exactly one component, so
the union of per-component results is the ground truth *when every component
query fits under SIS's 50-class ceiling*. Components that still overflow are
reported as unverifiable (the day split inside them cannot be checked this way).
"""
from __future__ import annotations

import json
import sys

sys.path.insert(0, "/home/april/repo/projects/better-sissearch")
import sissearch as ss        # noqa: E402
import scrape_full as sf      # noqa: E402

SUBJECTS = ["CSC", "ECO", "ENG", "FIN", "GEC", "MAT", "MED", "MUS", "PED", "PHY"]


def main() -> int:
    data = json.load(open("data/courses.json", encoding="utf-8"))
    by_sub: dict[str, set[str]] = {}
    for c in data["courses"]:
        by_sub.setdefault(c["subject"], set()).update(
            s["class_number"] for s in c["sections"])
    f = ss.Finder()
    bad = []
    for sub in SUBJECTS:
        truth: set[str] = set()
        unverifiable = []
        for comp in sf.COMPONENTS:
            d = f.search(sub, extra={ss.COMP: comp})
            if ss.overflow(d):
                unverifiable.append(comp)
                continue
            d["courses"] = f.expand(d["courses"], d)
            for c in d["courses"]:
                for s in c["sections"]:
                    truth.add(s["section"].split("(")[-1].rstrip(")"))
            f.ensure_form()
        mine = by_sub.get(sub, set())
        missing = truth - mine
        extra = mine - truth
        status = "OK" if not missing and not extra else "MISMATCH"
        print(f"{sub:4} mine={len(mine):4} component_truth={len(truth):4} "
              f"missing={len(missing):3} extra={len(extra):3} "
              f"unverifiable={unverifiable} -> {status}", flush=True)
        if missing or extra:
            bad.append({"subject": sub, "missing": sorted(missing)[:20],
                        "extra": sorted(extra)[:20]})
    print("queries:", f.queries)
    json.dump(bad, open("/tmp/verify_bad.json", "w"), indent=1)
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
