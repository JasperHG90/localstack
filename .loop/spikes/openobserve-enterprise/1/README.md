---
type: spike
title: Spike openobserve-enterprise/1
description: does the OpenObserve Enterprise v1.2.0 image have a linux/arm64 build that starts and answers /healthz 200 on arm64?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:33:07+00:00'
slug: openobserve-enterprise
n: 1
outcome_written: true
---

# Spike openobserve-enterprise/1

does the OpenObserve Enterprise v1.2.0 image have a linux/arm64 build that starts and answers /healthz 200 on arm64?

The command exited 0:

```
uv run python /tmp/claude-1000/s/257606435861/scratchpad/spike-ent/arm64_image.py
```

## Outcome

`public.ecr.aws/zinclabs/openobserve-enterprise:v1.2.0` is multi-arch: index `sha256:fd5a9d28b753...ffcc`, linux/amd64 `sha256:0f2427...ee15`, linux/arm64 `sha256:610b55...2e`. It pulled as arm64 and ran natively on an aarch64 host (no emulation). It logged "Starting OpenObserve v1.2.0" with 0 panics, `/healthz` answered 200, and `/config` reported `build_type: enterprise` (commit 511456cd). `o2cr.ai/openobserve/openobserve-enterprise` refused anonymous pulls ("denied: Not Authorized"), so use the ECR path.
This rules out "no arm64 build" and settles risk 1. Limits: this ran on local disk and SQLite on one arm64 dev host, not on an orangepi node, and memory use was not measured.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/arm64_image.py`: a copy of `/tmp/claude-1000/s/257606435861/scratchpad/spike-ent/arm64_image.py`, which the command used
