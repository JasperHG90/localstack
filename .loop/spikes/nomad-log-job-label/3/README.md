---
type: spike
title: Spike nomad-log-job-label/3
description: does socket-proxy 1.14.0 (pinned digest) run in front of a root podman 3.4.4 socket, which paths does Alloy v1.19.2 discovery.docker call through it (is networks needed), and does a GET-only allowlist refuse POST, inspect, logs, archive and exec?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T07:57:26+00:00'
slug: nomad-log-job-label
n: 3
outcome_written: true
---

# Spike nomad-log-job-label/3

does socket-proxy 1.14.0 (pinned digest) run in front of a root podman 3.4.4 socket, which paths does Alloy v1.19.2 discovery.docker call through it (is networks needed), and does a GET-only allowlist refuse POST, inspect, logs, archive and exec?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r5/r5.py
```

## Outcome

Exit 0. This ran locally against podman 3.4.4 (jammy apt, arm64, `podman system service`), not on a node. Three findings change the plan's design:
- **The proxy must run as root.** The image runs as 65534:65534. Against the root:root socket it logs `socket not available ... permission denied` and exits within 3 s. With `--user 0:0` it serves requests. The job needs `user = "root"`.
- **The allowlist must include `networks`.** Alloy v1.19.2 `discovery.docker` calls `HEAD /_ping` (refused with 405, and Alloy falls back without complaint), `GET /_ping`, `GET /v1.40/containers/json` and `GET /v1.40/networks` every refresh. The paths carry a version prefix, so the regex must allow one: `^/(v1\.[0-9]+/)?(_ping|version|containers/json|networks)$`. With `networks` refused, Alloy found **0 targets and still reported healthy**, so a wrong allowlist fails silently.
- **Everything else is refused.** With that GET-only allowlist the labelled container showed up with `alloc_id` and `job_name`. Every forbidden call was refused: POST create/stop/exec, DELETE and PUT archive got 405, and GET inspect, logs, archive, images, events, `networks/<name>`, `..` and `%2F` traversal, a trailing slash and the libpod paths got 403. The container kept running.

Not answered: whether 127.0.0.1:2375 is free on the five nodes, and the podman version and socket mode on a real node. SSH (publickey) and the Nomad API (403, no token) were both refused here.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r5.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-nomad-log-job-label-r5/r5.py`, which the command used
