# BetterSISSearch — source & data

This repository is the **development side** of BetterSISSearch: the site
source, the read-only SIS scraper, and the 2026-27 Term 2 class-schedule
snapshot. The published site is deployed from
`Josh-Zhangccc/better-sissearch` on GitHub Pages; this repository is not served.

## Layout

| path | what |
|---|---|
| `index.html`, `tutorial.html` | the static site (vanilla JS, no build step) |
| `assets/`, `assets/en/`, `assets/zh/` | screenshots used by the README and tutorial (en + zh, light + dark) |
| `data/courses.json` | the term snapshot the site loads (498 courses / 1574 sections) |
| `data/parts/<SUBJECT>.json` | raw per-subject scrape cache (resumable) |
| `data/sai_aie*_spring2027.json` | SAI official course pages for the college-run AIE exploration courses |
| `data/SCRAPE_REPORT.md` | scrape statistics, integrity checks and the AIE supplement |
| `scrape_full.py`, `sissearch.py`, `scrape.py` | SIS Class Search scraper and bucket logic |
| `apply_sai.py` | overlays the SAI time/lecturer data onto `data/courses.json` |
| `verify.py`, `verify2.py` | independent completeness checks |
| `server.py` | local static server with anonymous visit counting (dev only) |
| `publish.sh` | copies site files into the Pages repo and pushes |
| `AI_COLLABORATION_LOG.md` | the AI-collaboration log submitted with the entry |

## Refreshing the data

Prerequisites: Python 3.10+ and the read-only `cuhksz-cli` connector
(`connectors/cuhksz-cli`, with its own venv). The scraper performs only
Class Search queries — no enrollment, no state-changing calls.

```bash
# 1) SIS snapshot: writes data/parts/<subject>.json, then data/courses.json
<cuhksz-cli venv>/bin/python scrape_full.py
# 2) SAI supplements for AIE1902 / AIE1904 (idempotent; --dry-run to preview)
python3 apply_sai.py
# 3) integrity checks
python3 verify.py && python3 verify2.py
```

Re-running `scrape_full.py` resets the overlaid AIE staff/time back to `Staff`,
so always run `apply_sai.py` afterwards.

## Publishing

```bash
./publish.sh
```

It copies the site files and docs into `../better-sissearch-pages`, commits and
pushes; GitHub Pages rebuilds in about a minute. The published repository holds
only what the site needs (index/tutorial, README, docs, data, images) — not the
scraper, cache or logs.

## Privacy and boundaries

- The SIS side is **read-only**: Class Search queries only. The tool never adds
  to a cart, enrolls, drops or writes anything.
- `logs/`, `.salt`, `__pycache__/` and any credentials are excluded by
  `.gitignore`; the published package contains no credentials.
- Course data is public; a user's own selections stay in the browser
  (`localStorage`) and are never uploaded.
- College-run AIE1902 / AIE1904 times and instructors come from the SAI
  official course pages (2026-11-27/28); every other course keeps SIS's
  `Staff` where the instructor is not published.
