---
type: spike
title: Spike cluster-maintainer-sandbox/2
description: does PR 23's Grafeo memory code (C library v0.6.4, arm64) still open, write, checkpoint, reopen and read its graph after Landlock (data folder only) and a seccomp filter that blocks execve land on every thread, before or after the database is opened?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:14:43+00:00'
slug: cluster-maintainer-sandbox
n: 2
outcome_written: true
---

# Spike cluster-maintainer-sandbox/2

does PR 23's Grafeo memory code (C library v0.6.4, arm64) still open, write, checkpoint, reopen and read its graph after Landlock (data folder only) and a seccomp filter that blocks execve land on every thread, before or after the database is opened?

The command exited 0:

```
docker run --rm --read-only --cap-drop ALL --user 65532:65532 --cpus 4 --memory 1500m --network none --tmpfs /tmp -v /tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-2/lib:/w:ro -v spike-sandbox-2-data:/data -e LD_LIBRARY_PATH=/w golang:1.27-trixie /w/cluster-agent.test -test.v -test.run '^TestSpike$' -test.timeout 100s
```

## Outcome

Settles risk 2 on arm64; riscv64 was not tested. Both orders work: with the limits set before the graph is first opened, and with them set while it is open and Grafeo's own checkpoint thread is running. Each limited process then saved facts and 100,000 rows, let Grafeo's thread write a checkpoint with 0 failures, closed, reopened and read everything back, and passed PR 23's two memory tests. A new limited process also read the graph of one killed with SIGKILL.
The limits were on: every thread had the added seccomp filter, and Go code, a C thread started before the limits and Grafeo itself were refused files outside the data folder, and execve gave EPERM. A run without limits was refused nothing.
Setting them first has one side effect: Grafeo cannot read `/proc/meminfo` or its cgroup, so it takes a 768 MiB memory budget whatever the container's limit is (1125 MiB of 1500 MiB when opened first). In a smaller container that is over the limit, so set Grafeo's memory limit yourself, or open the graph first.
With cgo, Go's `AllThreadsSyscall` is refused ("operation not supported"). Two other ways reached all threads: the kernel's thread-sync flag (Landlock ABI 8 and up) and libpsx. In a trial run that was not recorded, libpsx killed the process until Landlock also allowed listing `/proc/PID/task`.
Limits: kernel 7.2 with Landlock ABI 10, the project's published shared library ("all" variant) and not the static riscv64 build of the PR's justfile, golang:1.27-trixie with Docker's default seccomp profile and no capabilities, one run of about 18 s. The checkpoint thread was started early by lowering its triggers. The seccomp filter blocks only execve and execveat; a stricter one needs its own check.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/aaa_spike_test.go`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-2/src/aaa_spike_test.go`, which the command used
- `files/spike_probe.go`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/spike-sandbox-2/src/spike_probe.go`, which the command used
