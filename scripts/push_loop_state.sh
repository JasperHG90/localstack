#!/bin/sh
# Pushes the loop's state to GitHub as part of a commit, so another machine can
# pull it. It never stops the commit: the next one tries again.

# git sets this only for a commit's own hooks, so CI and `prek run` push nothing.
[ -n "${GIT_INDEX_FILE:-}" ] || exit 0
command -v loopctl >/dev/null 2>&1 || exit 0

# In a worktree these name that worktree, and loopctl needs the primary checkout.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX
# Seconds for each call to GitHub. A push of this state takes about ten.
export LOOPCTL_NETWORK_TIMEOUT="${LOOPCTL_NETWORK_TIMEOUT:-30}"
said=$(loopctl state push 2>&1 </dev/null) ||
  printf 'loop state is not pushed, and the commit goes on:\n%s\n' "$said"
exit 0
