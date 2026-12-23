# BetterSISSearch — source & data

This repository is the **development side** of BetterSISSearch: the site
source, the read-only SIS scraper, the 2026-27 Term 2 class-schedule snapshot,
and the SIS Class Detail overlay. The published site is deployed from
`Josh-Zhangccc/better-sissearch` on GitHub Pages; this checkout is not served.

## Current state (2026-12-23 pre-refresh)

- `data/courses.json`: 903 courses / 2045 sections / 75 subjects (2042 open +
  3 closed AIE190x sections), 903 / 903 courses with a `detail` object.
  **This is a pre-refresh for the final
  2026-12-25 re-scrape, not the final snapshot; it is the current live version.**
- `snapshot_date`: 2026-12-23; `detail_meta.fetched_at`: 2026-12-23.
- The About dialog in `index.html` is synced to 2026-12-23. Update it with the
  final snapshot date on 25 Dec.
- The previous 2026-11-23 snapshot was 498 courses / 1574 sections / 53 subjects.

## Layout

| path | what |
|---|---|
| `index.html`, `tutorial.html` | the static site (vanilla JS, no build step) |
| `assets/`, `assets/en/`, `assets/zh/` | screenshots used by the README and tutorial (en + zh, light + dark) |
| `data/courses.json` | the term snapshot the site loads (903 courses / 2045 sections) |
| `data/index.json` | compact course index for AI retrieval (about 56 KB) |
| `data/instructors.json` | instructor -> open-section course codes (about 27 KB) |
| `data/subjects/<SUBJECT>.json` | full course records per subject, built by `build_ai_data.py` |
| `data/parts/<SUBJECT>.json` | parsed per-subject Class Search cache (resumable) |
| `data/detail_parts/<SUBJECT>_<CATALOG>.json` | parsed SIS Class Detail cache, public fields only |
| `data/sai_aie*_spring2027.json` | SAI official course pages for the college-run AIE exploration courses |
| `data/SCRAPE_REPORT.md` | scrape statistics, integrity checks, the AIE supplement and §10 (12-23) |
| `scrape_full.py`, `sissearch.py`, `scrape.py` | SIS Class Search scraper and bucket logic |
| `scrape_aie_closed.py` | adds the closed AIE1902 / AIE1904 sections from all-seats Class Search (`status: Closed`); read-only |
| `scrape_details.py` | read-only SIS Class Detail fetch, parse, cache and merge into `data/courses.json` |
| `apply_sai.py` | overlays the SAI time/lecturer data onto `data/courses.json` |
| `build_ai_data.py` | builds `data/index.json`, `data/instructors.json` and `data/subjects/*.json` from `data/courses.json` |
| `verify.py`, `verify2.py` | live independent completeness checks (read-only SIS) |
| `verify_details.py` | offline checks for Class Detail schema, coverage, text retention, caches and raw-HTML leakage |
| `tests/` | offline unit tests for the detail parser / detail scraper helpers |
| `server.py` | local static server with anonymous visit counting (dev only) |
| `publish.sh` | copies site files into the Pages repo and pushes |
| `llms.txt` | agent-facing data guide: schema, retrieval recipes and boundaries |
| `AI_COLLABORATION_LOG.md` | the history of the build and AI collaboration |

## Refreshing the data

Prerequisites: Python 3.10+ and the read-only `cuhksz-cli` connector
(`connectors/cuhksz-cli`, with its own venv). The SIS scripts need `bs4`, which
is in that venv; the system Python does not have it. The scraper performs only
Class Search / Class Detail **queries** — no enrollment, no cart, no state-changing
calls.

```bash
cd /home/april/repo/projects/better-sissearch
PY=/home/april/repo/connectors/cuhksz-cli/.venv/bin/python

# 1) SIS Class Search snapshot. scrape_full.py reads an existing
#    data/parts/<SUBJECT>.json cache when present, so move the old cache out of
#    the repo (e.g. to a local backup outside the repo) before a full refresh.
#    It writes data/parts/<subject>.json, data/courses.json (including
#    snapshot_date = today), data/subjects.json and data/failures.json.
$PY scrape_full.py
$PY scrape_full.py --only MAT CSC        # a few subjects only
$PY scrape_full.py --out data/next.json  # alternate output

# 2) AIE1902 / AIE1904: add sections that SIS currently marks closed, then
#    apply the SAI supplements (both idempotent; --dry-run to preview SAI)
$PY scrape_aie_closed.py
python3 apply_sai.py --dry-run
python3 apply_sai.py

# 3) SIS Class Detail overlay (read one representative section per course)
$PY scrape_details.py
$PY scrape_details.py --subject AIE MAT  # some subjects only
$PY scrape_details.py --course "AIE 3007"
$PY scrape_details.py --limit 5          # sample only
$PY scrape_details.py --refresh          # ignore the parsed-detail cache
$PY scrape_details.py --no-write         # refresh the cache only

# 4) AI retrieval slices (compact index + per-subject files; do not load
#    data/courses.json into a chat — it is about 1.6 MB)
python3 build_ai_data.py

# 5) Verification
$PY -m unittest discover -s tests -v
python3 verify_details.py                # offline, recomputable from cache
$PY verify.py                            # live read-only component checks
$PY verify2.py                           # live read-only per-course checks
```

`scrape_full.py` resets the SAI supplement's teacher/time data and drops closed
AIE190x sections, so always run `scrape_aie_closed.py` and then `apply_sai.py`
after it. `apply_sai.py` still fails if a whole overlaid course is missing, but
a single overlay section that SIS no longer lists is skipped with a WARN and the
rest of the overlay still applies. `scrape_details.py`
writes `snapshot_date` untouched and refreshes `detail_meta`; its cache loader
only reuses a detail file when `fetched_at >= snapshot_date`. On 2026-12-25,
moving to a newer snapshot date
therefore invalidates the old detail cache automatically; `--refresh` forces
the same behaviour explicitly. After a final re-scrape, re-check `data/parts`
for stale subject files and confirm `data/failures.json` only lists genuine
empty subjects.

## Class Detail schema and boundaries

Each course has an optional `detail` object (all 903 currently have one):

`units`, `components`, `required_components`, `requirements`,
`requirements_text`, `grading`, `instruction_mode`, `medium_of_instruction`,
`class_dates`, `description`, `sample_section`, `source`, `fetched_at`, plus an
optional `notes` list. `requirements_text` is the original requirement lines
joined with `" / "`, so the classification never drops a line. Component `type`
codes use the same vocabulary as Class Search `sections[].type`; a label that
cannot be mapped is kept as its label and recorded in `detail_meta.notes`.

**Do not invent section-level pairings.** SIS readable pages give course-level
`components` / `required_components` and free-text Enrollment Requirements, not
a LEC↔TUT binding. `sample_section` is only provenance for the fetched detail
page. Instructors in `detail` are never used to overwrite the Class Search
section instructors. Known 2026-12-23 caveats are enumerated in
`data/SCRAPE_REPORT.md` §10.4 and `detail_meta.notes` (26 `Seminar` label
fallbacks, DDA 6110 required TUT not open, MSE 4020 class-number drift).

## Cache and privacy red lines

- **SIS access is read-only.** Only Class Search queries and the result-row
  `View Details` action are posted (with the current payload state, like
  `Finder.expand`). Never cart, enrol, drop, swap or send any other write action.
- Use `/home/april/repo/connectors/cuhksz-cli/.venv/bin/python` and the existing
  `cuhksz-cli` session. Credentials live in the substrate; never read, print or
  write them, and never put them in this repository or any report.
- The SIS Class Detail page contains the signed-in student's name in the portal
  chrome. **Never store raw HTML or any page containing personal information.**
  `scrape_details.py` parses immediately and saves only the whitelisted public
  course fields. `data/detail_parts/` and `data/parts/` must contain parsed data
  only; `verify_details.py` checks the detail cache for raw HTML markers.
- Do not save `/tmp` copies, old parts directories, browser artifacts or
  credentials inside the repository. Old snapshot caches, if kept, belong
  outside the repo and must not be published.
- The snapshot is public course data only (course titles, times, instructors,
  rooms, requirement text, descriptions). A student's own selections stay in
  the browser (`localStorage`) and are never uploaded.
- Do not fabricate section pairing or fill missing SIS facts by guessing. Record
  disagreements in `detail_meta.notes` instead.

## 2026-12-25 final re-scrape checklist

1. Move/delete `data/parts` and the old `data/detail_parts`; run `scrape_full.py`.
2. Run `scrape_aie_closed.py`; then run `apply_sai.py`; confirm all 19
   AIE1902 / AIE1904 sections (16 open + 3 closed) have SAI data.
3. Run `scrape_details.py` (cache is invalidated by the new `snapshot_date`);
   confirm `detail_meta.courses_with_detail == count`.
4. Run `build_ai_data.py` so `data/index.json`, `data/instructors.json` and
   `data/subjects/*.json` match the refreshed snapshot.
5. Run the unit tests, `verify_details.py`, `verify.py`, `verify2.py`.
6. Update the snapshot date/counts in `README.md`, `data/SCRAPE_REPORT.md`
   §10, and the static date/fine print in `index.html`'s About dialog.
7. Check the final diff / repository for raw SIS HTML, PII, credentials and
   stray backup files before updating the live site. Do not publish the final
   snapshot until this checklist is done.

## Publishing

```bash
./publish.sh
```

It copies the site files and docs into `../better-sissearch-pages`, commits and
pushes; GitHub Pages rebuilds in about a minute. The published repository holds
only what the site needs (index/tutorial, README, docs, data, images) — not the
scraper, cache or logs. Do not run it during the 2026-12-23 local prep.

## Privacy and boundaries

- The SIS side is **read-only**: Class Search and Class Detail queries only.
  The tool never adds to a cart, enrolls, drops or writes anything.
- `logs/`, `.salt`, `__pycache__/` and any credentials are excluded by
  `.gitignore`; the published package contains no credentials.
- Course data is public; a user's own selections stay in the browser
  (`localStorage`) and are never uploaded.
- College-run AIE1902 / AIE1904 times and instructors come from the SAI
  official course pages (2026-11-27/28); every other course keeps SIS's
  `Staff` where the instructor is not published.
