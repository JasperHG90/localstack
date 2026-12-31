---
type: spike
title: Spike hermes-triages-github-issues/2
description: Does tailscale funnel --set-path publish one path to agentgateway on another host, which other paths does it open, and which tailscale versions are safe?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:42:43+00:00'
slug: hermes-triages-github-issues
n: 2
outcome_written: true
---

# Spike hermes-triages-github-issues/2

Does tailscale funnel --set-path publish one path to agentgateway on another host, which other paths does it open, and which tailscale versions are safe?

The command exited 0:

```
uv run --no-project python /tmp/claude-1000/s/726457985712/scratchpad/spike-r1/scripts/spike.py
```

## Outcome

Settles R1 for the config and path rules, on tailscale 1.98.9 to 1.98.10 or 1.102.0 and later. It ran tailscale's own `funnel` command code and Funnel ingress code (1.94.2 and 1.106.6) in front of agentgateway 1.8.1, with a fake daemon and test certificate, not a real tailnet.

- **Works:** `funnel --bg --https=8443 --set-path=P http://LAN-IP:PORT/P` accepts a backend on another host. The gateway sees the path `P` and the ts.net name as `Host`, and the body and signature header arrive unchanged. Without `/P` on the backend URL the gateway sees `/`, so the exact route misses.
- **Not exact on tailscale's side:** `P/` and `P/anything` also reach the gateway. All other paths, `..` tricks included, got 404 from tailscale, and an unpublished port or name was reset. The gateway's exact match kept every subpath away from the Hermes stand-in. In the lab, a GET on subpaths of the maintainer's webhook gave 403.
- **Hazard:** on 1.94.2 one request with the target `*` never returns and keeps one core busy after the client leaves (2 requests, 2.0 cores). Source at the tags checked: the guard is missing up to 1.98.8 and in 1.100.0. The Ansible role never upgrades tailscale, so firebat's version must be checked before Funnel goes on.
- **Not shown:** firebat's version (ssh was refused), the tailnet's Funnel and HTTPS settings, the real certificate, GitHub reaching port 8443, and tailscaled on firebat dialing radxa:8090.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/scripts/spike.py`, which the command used
- `files/spike_cli_test.go`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/scripts/spike_cli_test.go`, which the command used
- `files/spike_ingress_test.go`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/scripts/spike_ingress_test.go`, which the command used
- `files/cert_old_test.go`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/scripts/cert_old_test.go`, which the command used
- `files/cert_new_test.go`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r1/scripts/cert_new_test.go`, which the command used
