---
type: spike
title: Spike tf-validate-offline/5
description: If a networked init fills a private staging cache and each complete provider directory is then renamed into the shared -plugin-dir, does a failed fill leave nothing shared, and does a lock-less root then init offline from the shared dir?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T17:45:00+00:00'
slug: tf-validate-offline
n: 5
outcome_written: true
---

# Spike tf-validate-offline/5

If a networked init fills a private staging cache and each complete provider directory is then renamed into the shared -plugin-dir, does a failed fill leave nothing shared, and does a lock-less root then init offline from the shared dir?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/bin/staged_fill.sh
```

## Outcome

A fill that failed with the registry unreachable left zero files in the shared plugin directory and removed its staging directory. A fill that succeeded renamed `registry.terraform.io/hashicorp/null/3.3.2/linux_arm64` into the shared directory, and a lock-less `-plugin-dir` init then passed with HTTP(S)_PROXY pointed at a closed port. A second fill of the same version kept the existing entry and left no staging directory. Because the shared directory only ever gains a whole platform directory by a rename on the same filesystem, an interrupted or concurrent fill cannot leave a partial entry there, with or without a lock file. This settles R5, raised as finding p1 in plan round 1. A process killed mid-fill leaves its staging directory behind, outside the shared directory; the script removes staging directories older than a day.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/staged_fill.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/bin/staged_fill.sh`, which the command used
