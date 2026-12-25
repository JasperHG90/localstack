---
type: spike
title: Spike cluster-maintainer-sandbox/2
description: does PR 23's Grafeo memory code (C library v0.6.4, arm64) still open, write, checkpoint, reopen and read its graph after Landlock (data folder only) and a seccomp filter that blocks execve land on every thread, before or after the database is opened?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:14:21+00:00'
slug: cluster-maintainer-sandbox
n: 2
outcome_written: false
---

# Spike cluster-maintainer-sandbox/2

does PR 23's Grafeo memory code (C library v0.6.4, arm64) still open, write, checkpoint, reopen and read its graph after Landlock (data folder only) and a seccomp filter that blocks execve land on every thread, before or after the database is opened?

The command exited 0:

```
docker run --rm --read-only --cap-drop ALL --user 65532:65532 --cpus 4 --memory 1500m --network none --tmpfs /tmp -v /tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-2/lib:/w:ro -v spike-sandbox-2-data:/data -e LD_LIBRARY_PATH=/w golang:1.27-trixie /w/cluster-agent.test -test.v -test.run '^TestSpike$' -test.timeout 100s
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/aaa_spike_test.go`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-2/src/aaa_spike_test.go`, which the command used
- `files/spike_probe.go`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-2/src/spike_probe.go`, which the command used
