#!/usr/bin/env bash
# usage: publish_logs.sh <src_dir> <dest_subdir>   (pushes files to branch render-logs so they can be inspected)
set -e
URL="https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
rm -rf /tmp/rl
git clone --depth 1 --branch render-logs "$URL" /tmp/rl 2>/dev/null || { mkdir /tmp/rl; cd /tmp/rl; git init -q -b render-logs; git remote add origin "$URL"; }
cd /tmp/rl; git config user.name mindfact-bot; git config user.email mindfact-bot@users.noreply.github.com
rm -rf "$2"; mkdir -p "$2"; cp -r "$1"/. "$2"/ 2>/dev/null || true
git add -A; git commit -q -m "logs $2 from ${GITHUB_SHA}" || true
git push -q origin HEAD:render-logs
