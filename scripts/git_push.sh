#!/usr/bin/env bash
set -euo pipefail

MSG="${1:-Update}"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Not a git repository"
  exit 1
fi

BRANCH=$(git rev-parse --abbrev-ref HEAD)

# Stage all changes
git add -A

# Commit only if there are changes
if git diff --cached --quiet && git diff --quiet; then
  echo "No changes to commit"
else
  git commit -m "$MSG"
fi

# Push current branch to origin
git push -u origin "$BRANCH"

echo "Pushed branch: $BRANCH"
