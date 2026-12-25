---
type: spike
title: Spike tf-validate-offline/2
description: Can one networked init per root with TF_PLUGIN_CACHE_DIR fill a cache from which both real roots, with the primary checkout's lock files, then init with the network cut and get exactly the locked provider versions?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T17:40:59+00:00'
slug: tf-validate-offline
n: 2
outcome_written: true
---

# Spike tf-validate-offline/2

Can one networked init per root with TF_PLUGIN_CACHE_DIR fill a cache from which both real roots, with the primary checkout's lock files, then init with the network cut and get exactly the locked provider versions?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/bin/roots_offline.sh
```

## Outcome

Starting from an empty cache, one networked `terraform init -backend=false` per root with `TF_PLUGIN_CACHE_DIR` set and the primary checkout's lock files filled the cache. A second init of both real roots with `-plugin-dir` pointed at that cache then succeeded with HTTP(S)_PROXY pointed at a closed port. The installed providers matched each lock file's versions exactly (aws 6.69.1, random 3.8.1 and 3.9.0, not the newer 6.75.0 and 3.9.1 the registry offers), and neither lock file changed. A cache filled by `TF_PLUGIN_CACHE_DIR` is a valid `-plugin-dir`, so the networked init is the fill step. This settles R2.

Ruled out on the way, run by hand before this spike: `terraform providers mirror` on a root never initialized ignores the lock file and picks the newest version (aws 6.75.0), so it cannot fill the cache.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/roots_offline.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/bin/roots_offline.sh`, which the command used
