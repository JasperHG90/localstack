---
type: spike
title: Spike hermes-market-plugins/2
description: Can market-desk's data environment be built on the Intel Mac with security.allow_lazy_installs false, and how long and how big is it?
tags:
- spike
generated:
  by: process:loopctl/4.4.0
  at: '2027-01-01T19:17:32+00:00'
slug: hermes-market-plugins
n: 2
outcome_written: true
---

# Spike hermes-market-plugins/2

Can market-desk's data environment be built on the Intel Mac with security.allow_lazy_installs false, and how long and how big is it?

The command exited 0:

```
uv run python /tmp/claude-1000/s/423458436875/scratchpad/spike-market/driver.py remote_r2.py
```

## Outcome

The environment builds on the Intel Mac (x86_64, macOS 26.7.5) with `security.allow_lazy_installs: false`. This settles risk 2.

- `hermes market-desk setup`, without an address, finished in 89 s with an empty cache. A second run took 3.8 s and passed.
- The setting was active: the same build without `explicit=True` was refused. `desk.install` passes `explicit=True`, so the setting does not stop it.
- Disk: 903 MB for the environment, 113 MB for Hermes's own Python and uv, 922 MB of download cache. The whole scratch home was 2.5 GB, so plan for that and not for 1.1 GB. 599 MB of it was in `Library`, not looked into.
- `market_data` gave a price for AAPL (last day 2026-12-31). The first call took 32 s, because it starts the data worker. The worker used about 230 MB of memory after it.
- Without an address, filings are refused at once with a message that asks for one.

Limits: one build, one symbol, a scratch home in the temp folder. Not tested: the build from the Nomad job, and a build without internet.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/driver.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/driver.py`, which the command used
- `files/common.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/common.py`, which the command used
- `files/remote_r2.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/spike-market/remote_r2.py`, which the command used
