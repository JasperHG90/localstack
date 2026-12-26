---
type: spike
title: Spike cluster-maintainer-deploy/3
description: Which grants let an OpenObserve service account run PromQL on any metric and search the nomad and journal logs, while traces and other log streams answer 403?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-26T21:46:24+00:00'
slug: cluster-maintainer-deploy
n: 3
outcome_written: true
---

# Spike cluster-maintainer-deploy/3

Which grants let an OpenObserve service account run PromQL on any metric and search the nomad and journal logs, while traces and other log streams answer 403?

The command exited 0:

```
/tmp/claude-1000/s/852205602085/scratchpad/board/grants.sh
```

## Outcome

`logs:nomad=AllowGet`, `logs:journal=AllowGet` and `metrics:_all_default=AllowGet` are enough and no more. With them the account searches both log streams and runs PromQL on plain metrics and expressions. Traces and the log streams `_llm_scores` and `_o2_dbm_server` answer 403. Without the metrics grant every PromQL query answers 403.

Two things need no grant: listing the organization's users, and writing rows to a log stream. The script that makes these logins already says the second. This settles the risk. The temporary account and role were deleted.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/grants.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/board/grants.sh`, which the command used
