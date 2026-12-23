#!/usr/bin/env bash
# Publish the static site + docs to the GitHub Pages repo, then push.
# Usage: ./publish.sh
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DST="$SRC/../better-sissearch-pages"

files=(index.html tutorial.html README.md AI_COLLABORATION_LOG.md llms.txt data/courses.json data/index.json data/instructors.json data/SCRAPE_REPORT.md data/sai_aie1902_spring2027.json data/sai_aie1904_spring2027.json apply_sai.py)
assets=(fig-confirm.png fig-confirm-dark.png fig-find.png fig-find-dark.png fig-sections.png fig-sections-dark.png sis-cart.png flow-compare.png sis-added.png bettersis-plan.png bettersis-classnumbers.png fig-blocks.png fig-blocks-dark.png fig-auto-modal.png fig-auto-modal-dark.png fig-auto-result.png fig-auto-result-dark.png github-avatar.png)

en_assets=(flow-compare-en.png bettersis-plan-en.png bettersis-classnumbers-en.png)

zh_assets=(fig-find.png fig-find-dark.png fig-sections.png fig-sections-dark.png fig-confirm.png fig-confirm-dark.png fig-blocks.png fig-blocks-dark.png fig-auto-modal.png fig-auto-modal-dark.png fig-auto-result.png fig-auto-result-dark.png)

mkdir -p "$DST/data" "$DST/data/subjects" "$DST/assets" "$DST/assets/en" "$DST/assets/zh"
for f in "${files[@]}"; do cp "$SRC/$f" "$DST/$f"; done
rsync -a --delete "$SRC/data/subjects/" "$DST/data/subjects/"
for f in "${assets[@]}"; do cp "$SRC/assets/$f" "$DST/assets/$f"; done
for f in "${en_assets[@]}"; do cp "$SRC/assets/en/$f" "$DST/assets/en/$f"; done
for f in "${zh_assets[@]}"; do cp "$SRC/assets/zh/$f" "$DST/assets/zh/$f"; done
touch "$DST/.nojekyll"

cd "$DST"
if [ -n "$(git status --porcelain)" ]; then
  git add -A
  git -c user.name="Josh-Zhangccc" -c user.email="Josh-Zhangccc@users.noreply.github.com" commit -m "Update site from working copy"
  git push
  echo "pushed; GitHub Pages rebuilds in ~1 minute"
else
  echo "no changes"
fi
