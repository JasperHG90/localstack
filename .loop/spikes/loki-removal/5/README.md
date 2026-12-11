---
type: spike
title: Spike loki-removal/5
description: 'Does anything besides Alloy read or write Loki: repo references, live Consul services or Nomad jobs naming loki/3100, or Loki query requests after Grafana stopped that no loop live check explains?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:07:09+00:00'
slug: loki-removal
n: 5
outcome_written: true
---

# Spike loki-removal/5

Does anything besides Alloy read or write Loki: repo references, live Consul services or Nomad jobs naming loki/3100, or Loki query requests after Grafana stopped that no loop live check explains?

The command exited 0:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/check_loki_readers_v2.py
```

## Outcome

Exit 0. Nothing besides Alloy reads or writes Loki.

- Repo: 18 matches for Loki's address, job, service or port; 17 are the entries this plan removes, 1 is an unrelated `~3100 MHz` comment. 0 unexpected.
- Live: 35 Consul services, 0 besides `loki` use 192.168.2.47:3100 or name loki. 33 Nomad jobs inspected; only alloy, loki, seaweedfs (the loki IAM role this plan removes) and embark (a comment) match. The 13 unreadable names are Consul services that are not jobs (404).
- Loki's own logs in OpenObserve's `nomad` stream (reach 2026-12-10T12:27Z onward, about 30 h; the stream holds nothing older): 7,379 query-path lines, tracking Grafana at 300/h until Grafana's last line at 2026-12-11T10:44:17Z. After that exactly one request: 2026-12-11T11:52:51Z, a range query on `nomad_job=~"oauth2-proxy.*"`, 4.5 min after the `nomad_job` label first appeared (11:48:22Z, the nomad-log-job-label apply). That is nomad-log-job-label's signed eval row r6, which ran a Loki query for `nomad_job="oauth2-proxy"` right after its apply. No query since.

Settles R1: no standing reader in the repo, Consul or Nomad, and the one post-Grafana query is a loop live check. Limit: the log window is 30 h, not 7 days, and a job outside the repo that registers no Consul service would not be seen (listing all Nomad jobs is denied to this token). spike:loki-removal/3 and /4 ran the same checks without the attribution and exited 1 on that single query; cite /5.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_loki_readers_v2.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/check_loki_readers_v2.py`, which the command used
