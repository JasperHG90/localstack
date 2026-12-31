---
type: spike
title: Spike triage-label-through-lab-auth/1
description: Can a label on an issue start a shared workflow from another repository that joins the tailnet with lab-auth, holds an identity token that names that workflow and the person, and reaches Hermes's webhook?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T20:13:10+00:00'
slug: triage-label-through-lab-auth
n: 1
outcome_written: true
---

# Spike triage-label-through-lab-auth/1

Can a label on an issue start a shared workflow from another repository that joins the tailnet with lab-auth, holds an identity token that names that workflow and the person, and reaches Hermes's webhook?

The command exited 0:

```
gh api repos/JasperHG90/lab-auth-probe/actions/runs/53031217569/jobs --jq '.jobs[0]|"\(.id) \(.conclusion) \(.started_at) \(.completed_at)"' && gh api repos/JasperHG90/lab-auth-probe/actions/jobs/$(gh api repos/JasperHG90/lab-auth-probe/actions/runs/53031217569/jobs --jq '.jobs[0].id')/logs | cut -c30- | grep -E '^\{|^[0-9]+$'
```

## Outcome

Yes. Settles R1.

In the private throwaway repository `lab-auth-probe`, a label on an issue started a workflow that called a shared one by its full path at `main`. The job took 12 seconds. The recorded command reads that run's log.

- `lab-auth` from localstack's `main` joined the tailnet from another repository, in Environment `lab`, with no Vault role.
- The identity token's `job_workflow_ref` names the shared file at `refs/heads/main`, while `workflow_ref` names the caller. `repository_owner_id` and `actor_id` are both the operator's.
- `$GITHUB_EVENT_PATH` in the shared workflow holds the caller's event: action, label, sender, issue and repository.
- The post reached Hermes through HAProxy and agentgateway. Hermes answered 404 "Unknown route", which is its answer to a wrong signature; the signature was wrong on purpose.

Not covered: the shared file in one repository and the caller in another (both were in the probe), Vault's role, a right signature.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/shared.yaml`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/probe/.github/workflows/shared.yaml`, which the command used
- `files/hermes.yaml`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/probe/.github/workflows/hermes.yaml`, which the command used
