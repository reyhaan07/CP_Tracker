#!/usr/bin/env bash
# Commit the output folder and push it. Needs FOLDER and MESSAGE.
set -euo pipefail

if [ ! -d "$FOLDER" ] || [ -z "$(git status --porcelain -- "$FOLDER")" ]; then
  echo "Nothing new to commit."
  exit 0
fi

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -- "$FOLDER"
git commit --quiet --message "${MESSAGE:-Update CP stats}"

for _ in 1 2 3; do
  if git push --quiet; then
    echo "Pushed: $(git log -1 --format=%s)"
    exit 0
  fi
  # Someone pushed since the checkout. Put this commit on top of theirs; the
  # log is text that only this job writes, so there is nothing to conflict with.
  git pull --quiet --rebase || break
done

echo "::error title=CP Tracker::Could not push the log. The job needs 'permissions: contents: write', and the branch must accept pushes from Actions."
exit 1
