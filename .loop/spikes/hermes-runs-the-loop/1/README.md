---
type: spike
title: Spike hermes-runs-the-loop/1
description: When two clones both move loop state, do loopctl 4.4.1's state push and state pull refuse, or can one silently overwrite the other's records?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:50:06+00:00'
slug: hermes-runs-the-loop
n: 1
outcome_written: true
---

# Spike hermes-runs-the-loop/1

When two clones both move loop state, do loopctl 4.4.1's state push and state pull refuse, or can one silently overwrite the other's records?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/133574640528/scratchpad/spike-r3/two_clones.py
```

## Outcome

No silent overwrite, so this settles risk 3 for `state push` and `state pull`. With both clones one commit ahead of their common state, B's push and plain pull both refused ("this clone's refs/heads/loop-state has 1 commit(s) origin's lacks, and origin's has 1 commit(s) this clone lacks; loopctl never merges state") and moved neither side.
`state pull --replace` is the one lossy step. It took the remote's state and deleted B's own plan from disk, but printed a backup ref (`refs/loop-backup/state-TIME`, in B only). `git show BACKUP_REF:.loop/plans/SLUG/README.md` read the plan back, and B then pushed it. The refusal names `--replace` as its fix, so Hermes must ask first. When both had edited one plan and B's edit was uncommitted, push, pull and `--replace` all refused and kept both edits.
Workable order: pull, work, push, then the other side pulls; no divergence. An unchanged B that was behind fast-forwarded on a plain pull. A B with only an uncommitted new plan was told to pull first, and kept its plan.
A remote with a config and no state branch: pull refused with "origin holds no refs/heads/loop-state" and offered `state pull --none`. A remote that rejects the branch: push exited 1 with "git refused refs/heads/loop-state ([remote rejected] (pre-receive hook declined)); nothing moved on origin", and B's files stayed whole. B's state was already committed locally by then, so it diverges once the other side pushes.
Limits: the state moved was plan files, not tickets. Registering a ticket needs the `ticket_register` tool, which this session did not have; the divergence check compares commits, whatever files they hold. Landed refs and two pushes at the same instant were not run. A clone set up by `state pull` alone had no pre-push hook, and a raw `git push --force` of `loop-state` was not tested.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/two_clones.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r3/two_clones.py`, which the command used
