#!/bin/sh
# Checks out one commit of the loop harness: fetch_loop_harness.sh COMMIT FOLDER
# Its repository is private, so this needs the operator's GitHub login.
set -e
commit=$1 folder=$2
# Set, they would point the commands below at another repository.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
if [ "$(git -C "$folder" rev-parse HEAD 2>/dev/null)" != "$commit" ] || [ ! -e "$folder/.git" ]; then
  mkdir -p "$folder"
  git init -q "$folder"
  # An empty helper first drops the ones git is set up with. The dev container's asks the host,
  # which can take minutes to fail.
  if gh auth status >/dev/null 2>&1; then
    git -C "$folder" config --replace-all credential.helper ''
    git -C "$folder" config --add credential.helper '!gh auth git-credential'
  fi
  GIT_TERMINAL_PROMPT=0 git -C "$folder" fetch -q --depth 1 \
    https://github.com/JasperHG90/loop-engineering-harness "$commit"
  git -C "$folder" checkout -q --detach "$commit"
  echo fetched
fi
# Nothing but the commit's own files may reach the image or the Mac.
git -C "$folder" reset -q --hard
git -C "$folder" clean -qfdx
