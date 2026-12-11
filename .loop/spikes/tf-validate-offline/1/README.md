---
type: spike
title: Spike tf-validate-offline/1
description: Does terraform 1.16.5 init -backend=false -plugin-dir=DIR, with the network cut, install exactly the version and hash a root's lock file pins, and refuse when the pinned version is missing or its bytes differ?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T17:40:56+00:00'
slug: tf-validate-offline
n: 1
outcome_written: true
---

# Spike tf-validate-offline/1

Does terraform 1.16.5 init -backend=false -plugin-dir=DIR, with the network cut, install exactly the version and hash a root's lock file pins, and refuse when the pinned version is missing or its bytes differ?

The command exited 0:

```
bash /tmp/claude-1000/s/982613833943/scratchpad/bin/fake_lock.sh
```

## Outcome

With HTTP(S)_PROXY pointed at a closed port, `terraform init -backend=false -plugin-dir=DIR` on Terraform 1.16.5 works offline from an unpacked plugin directory and honors the lock file. With 1.0.0 and 1.1.0 of a fake provider on disk and the lock pinning 1.0.0, it installs 1.0.0. It exits 1 when the pinned 1.0.0 is missing (1.1.0 alone does not satisfy it), and exits 1 when the 1.0.0 file's bytes differ from the lock's h1 hash. So `-plugin-dir` keeps the lock's version and hash pins and never reaches the registry. This settles R1.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/fake_lock.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/bin/fake_lock.sh`, which the command used
