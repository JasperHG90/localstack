---
type: spike
title: Spike triage-label-through-lab-auth/1
description: Can a label on an issue start a shared workflow from another repository that joins the tailnet with lab-auth, holds an identity token that names that workflow and the person, and reaches Hermes's webhook?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:12:47+00:00'
slug: triage-label-through-lab-auth
n: 1
outcome_written: false
---

# Spike triage-label-through-lab-auth/1

Can a label on an issue start a shared workflow from another repository that joins the tailnet with lab-auth, holds an identity token that names that workflow and the person, and reaches Hermes's webhook?

The command exited 0:

```
gh api repos/JasperHG90/lab-auth-probe/actions/runs/53031217569/jobs --jq '.jobs[0]|"\(.id) \(.conclusion) \(.started_at) \(.completed_at)"' && gh api repos/JasperHG90/lab-auth-probe/actions/jobs/$(gh api repos/JasperHG90/lab-auth-probe/actions/runs/53031217569/jobs --jq '.jobs[0].id')/logs | cut -c30- | grep -E '^\{|^[0-9]+$'
```

## Outcome

Not written yet: the plan_spike_note tool writes it.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/shared.yaml`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/probe/.github/workflows/shared.yaml`, which the command used
- `files/hermes.yaml`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/probe/.github/workflows/hermes.yaml`, which the command used
