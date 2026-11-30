#!/usr/bin/env bash
# Run every prek hook on the files the next commit could hold: tracked files
# and untracked ones git does not ignore. `prek run --all-files` reads git's
# index, so a new file nobody has staged yet would skip every hook and fail
# only at commit.
set -euo pipefail

bash scripts/seed_worktree.sh

files=()
while IFS= read -r -d '' path; do
    # A tracked file deleted from disk is still in the index.
    [ -e "$path" ] && files+=("$path")
done < <(git ls-files -z --cached --others --exclude-standard)

prek run --files "${files[@]}"
