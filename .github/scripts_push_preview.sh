#!/usr/bin/env bash
# Usage: push_preview.sh <dir-or-files...>  -> force-pushes them to the orphan branch "previews"
set -euo pipefail
tmp=$(mktemp -d)
cp -r "$@" "$tmp/"
cd "$tmp"
git init -q -b previews
git -c user.name="dash-bot" -c user.email="actions@users.noreply.github.com" add -A
git -c user.name="dash-bot" -c user.email="actions@users.noreply.github.com" commit -qm "preview ${GITHUB_RUN_ID:-local}"
git push -qf "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" previews
