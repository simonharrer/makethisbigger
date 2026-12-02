#!/bin/sh
# Publishes this folder to the gh-pages branch, which GitHub Pages serves at https://visual-mode.com
# Usage: site/publish.sh ["commit message"]
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
tmp=$(mktemp -d)
trap 'git -C "$repo" worktree remove --force "$tmp" 2>/dev/null || true' EXIT
git -C "$repo" fetch -q origin gh-pages 2>/dev/null || true
if git -C "$repo" show-ref -q --verify refs/remotes/origin/gh-pages; then
  git -C "$repo" worktree add -q -B gh-pages "$tmp" origin/gh-pages
else
  git -C "$repo" worktree add -q --orphan -b gh-pages "$tmp"
fi
git -C "$tmp" rm -rq --ignore-unmatch .          # the branch holds exactly what this folder holds
cp -R "$here"/. "$tmp"/
rm -f "$tmp/publish.sh" "$tmp/build-changelog.py"
python3 "$here/build-changelog.py" "$tmp"   # changelog/index.html from CHANGELOG.md
cp "$repo/install.sh" "$tmp/install.sh"   # served as https://visual-mode.com/install.sh
find "$tmp" -name .DS_Store -delete
git -C "$tmp" add -A
if git -C "$tmp" diff --cached --quiet; then echo "nothing new to publish"; exit 0; fi
git -C "$tmp" commit -q -m "${1:-Publish website}"
git -C "$tmp" push -q origin gh-pages
echo "published $(git -C "$tmp" rev-parse --short HEAD) to gh-pages"
