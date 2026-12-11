---
type: spike
title: Spike loki-removal/4
description: 'Does anything besides Alloy read or write Loki: repo references, live Consul services or Nomad jobs naming loki/3100, or query requests in Loki''s own logs after Grafana stopped?'
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:05:48+00:00'
slug: loki-removal
n: 4
outcome_written: true
---

# Spike loki-removal/4

Does anything besides Alloy read or write Loki: repo references, live Consul services or Nomad jobs naming loki/3100, or query requests in Loki's own logs after Grafana stopped?

The command exited 1:

```
uv run python /tmp/claude-1000/s/982613833943/scratchpad/spike-r1/check_loki_readers.py
```

## Outcome

Exit 1. The only reader left is one ad hoc API query since Grafana stopped. Nothing standing reads Loki.
- Check 1 (repo): 18 matches. 17 are the entries the plan removes (loki.hcl, the 5 port-3100 rules, bucket, credential, keyless role, Alloy's push URL). The other is a `~3100 MHz` comment in registry.hcl. 0 unexpected.
- Check 2 (live): Consul has 35 services, and 0 besides `loki` use 192.168.2.47:3100 or name loki in tags, meta or proxy. 33 Nomad jobs inspected. Only alloy, loki, seaweedfs (8 loki IAM mentions for the bucket and role the plan removes, no 3100) and embark (a comment) match. The 13 names that were not readable are Consul services that are not jobs (404).
- Check 3 (OpenObserve `nomad`, column `task`, because `nomad_job` only starts 2026-12-11 11:50Z): 66,600 Loki lines, but the stream only reaches back to 2026-12-10T12:27Z (about 30 h, not 7 days). It has 7,379 query lines. They track Grafana (300/h, Grafana's last line 2026-12-11T10:44:17Z). After that there is exactly 1 request (1 traceID, 5 lines) at 2026-12-11T11:52:51Z: a 10-minute metric range query on `nomad_job=~"oauth2-proxy.*"` that returned 200. That shape is a person or agent checking, not a scheduled reader. It is not Alloy, which only pushes. Nothing has queried Loki since (6 h).
Settles R1 only in part. There is no standing consumer in the repo, Consul or Nomad, but the risk's "a person or tool querying its API" did happen once. Who sent the 11:52Z query is not known. The operator should confirm it was them or an agent before Loki goes.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_loki_readers.py`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/spike-r1/check_loki_readers.py`, which the command used
