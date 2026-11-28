#!/usr/bin/env python3
"""Print the anonymous usage report from logs/hits.tsv.

Each line is: timestamp, day, visitor key, path.
The key is a daily-salted hash, so "visitors" counts distinct browsers per
day and cannot be followed across days.
"""
import argparse
import collections
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
HITS = os.path.join(ROOT, "logs", "hits.tsv")


def load():
    days = collections.OrderedDict()
    if not os.path.exists(HITS):
        return days
    with open(HITS, encoding="utf-8", errors="replace") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 4:
                continue
            ts, day, key, path = parts
            d = days.setdefault(day, {"views": 0, "keys": set(), "guide": 0,
                                      "boots": set(), "hours": collections.Counter()})
            d["hours"][ts[11:13]] += 1
            if path == "/data/courses.json":
                d["boots"].add(key)
                continue
            d["views"] += 1
            d["keys"].add(key)
            if path == "/tutorial.html":
                d["guide"] += 1
    return days


def main():
    ap = argparse.ArgumentParser(description="BetterSISSearch usage report")
    ap.add_argument("--hours", metavar="YYYY-MM-DD", help="hourly breakdown for one day")
    args = ap.parse_args()

    days = load()
    if not days:
        print("no hits yet (logs/hits.tsv is empty or missing)")
        return

    print(f"{'date':<12}{'views':>7}{'visitors':>10}{'booted':>8}{'guide':>7}")
    print("-" * 45)
    tv = tg = 0
    for day in sorted(days):
        d = days[day]
        tv += d["views"]
        tg += d["guide"]
        print(f"{day:<12}{d['views']:>7}{len(d['keys']):>10}{len(d['boots']):>8}{d['guide']:>7}")
    print("-" * 45)
    print(f"{'total':<12}{tv:>7}{'':>10}{'':>8}{tg:>7}")
    print("\nvisitors = distinct browsers per day (daily salt, no cross-day link)")
    print("booted   = visitors whose browser actually loaded the course data")

    if args.hours:
        d = days.get(args.hours)
        if not d:
            print(f"\nno data for {args.hours}")
            return
        top = max(d["hours"].values())
        print(f"\n{args.hours} by hour")
        for h in sorted(d["hours"]):
            n = d["hours"][h]
            print(f"  {h}:00  {n:>4}  {'#' * max(1, round(n * 30 / top))}")


if __name__ == "__main__":
    main()
