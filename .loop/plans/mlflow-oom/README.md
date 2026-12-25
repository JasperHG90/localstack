---
type: plan
title: 'Plan: mlflow-oom'
description: Stop MLflow's OOM restart loop by moving its jobs to MLflow's executor engine with one job of each type at a time, and raising its memory to 1536 MB and cpu to 1000 MHz.
tags:
- plan
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-03T11:33:24+00:00'
slug: mlflow-oom
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# mlflow-oom

<!-- This template was registered in planning. To capture an idea as a stub
instead (intent for later, promoted by the operator), write the plan with
`status: draft` in its front matter before running loopctl ticket register.
A hand-written plan's front matter needs type: plan, title, description and
slug; loopctl ticket register fills in generated. Optional: epic, depends_on,
priority, status, strictness and blocking. -->

Relayed from: none
<!-- When this ticket carries a finding raised while building another ticket,
replace "none" with that ticket's slug and the finding, in one line (ADR 0001). -->

## Intent

MLflow on orangepi4a is OOM-killed and restart-loops: the new alloc reached
its 768 MiB cap 49 s after start, at about 6.4 GHz against a 500 MHz ask.
MLflow 3.18 starts its job runner by default: one Huey consumer process per
job type (7), a periodic-task consumer with 5 workers, and a subprocess per
job, with judges, Detect Issues and evaluate each allowed 10 at once
(`MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS`, default 10). Jobs left unfinished
are queued again at every boot.

This ticket changes `deployments/applications/services/mlflow.hcl`: jobs run
on MLflow's opt-in executor engine (`MLFLOW_SERVER_JOB_EXECUTION_ENGINE=executor`),
which uses one runner process with a subprocess per job instead of 7 Huey
consumers, at most one job of each type at a time, memory 768 to 1536 MB and cpu 500 to
1000 MHz so Nomad reserves what MLflow really uses. Locally that boots at about
730 MB with a job adding about 200 MB, against 1.64 GiB on the default engine
(`spike:mlflow-oom/3`, `spike:mlflow-oom/4`). The executor bounds each job
type by its own `max_workers`, so three variables set to 1 cover the six job
types this lab can start: `MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS` (judges,
Detect Issues, evaluate), `MLFLOW_SERVER_ONLINE_SCORING_MAX_WORKERS` (online
trace and session scorers) and `MLFLOW_SERVER_SCHEDULED_ISSUE_DETECTION_MAX_WORKERS`.
`optimize_prompts` stays at its fixed 2; nothing here optimizes prompts.
Different types can still overlap; at about 200 MB a job, 1536 MB holds about
three at once beside the boot. Periodic tasks stay: the executor
runner starts their consumer regardless of
`MLFLOW_SERVER_JOB_ENABLE_PERIODIC_TASKS`. It worked when the alloc stays
running with no OOM event for 24 h after the apply, `/health` stays passing,
and a UI judge run completes.

## Problems

- P1: MLflow's job runner spawns more processes at boot and per job than 768 MB holds, so the task is OOM-killed and loops.
- P2: The 500 MHz ask is far below what MLflow uses, so Nomad plans orangepi4a with room it does not have.

## Goals

- G1: MLflow stays up on orangepi4a under its own memory cap.
- G2: The job's resource ask matches its real use.

## Outcomes

### O1: MLflow runs jobs on the executor engine, one job of each type at a time, under 1536 MB
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/mlflow.hcl`, `MLFLOW_SERVER_JOB_EXECUTION_ENGINE`, `MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS`, `MLFLOW_SERVER_ONLINE_SCORING_MAX_WORKERS`, `MLFLOW_SERVER_SCHEDULED_ISSUE_DETECTION_MAX_WORKERS`
- checked by: `nomad alloc status` of the new alloc shows no OOM event 24 h after apply, memory use below 1536 MiB, and a judge run from the UI completes
- seen by: operator

### O2: The job asks 1000 MHz and the docs give the new numbers
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `deployments/applications/services/mlflow.hcl`, `.okf/nodes/orangepi4a.md`, `.okf/components/mlflow.md`
- checked by: `terraform plan` of the applications root shows only `nomad_job.mlflow` changing, and `kmctl check` passes
- seen by: operator

## Could invalidate this plan

- R1: orangepi4a may no longer have 768 MB more unreserved memory than when `spike:mlflow-tracing/5` measured 2024 MB free, so 1536 MB would not place. Settled by `spike:mlflow-oom/1`: 1256 MB free today, 488 MB left after the raise.
- R2: The memory may not come from the job runner (for example a leak in the auth plugin, or one requeued job larger than 1536 MB), so the change would not stop the OOM. Settled by `spike:mlflow-oom/3` (the Huey job runner holds 83% of a 1.64 GiB boot) and `spike:mlflow-oom/4` (executor engine boots at about 730 MB, one job subprocess about 200 MB, runner starts cleanly and claims a job). The 200 MB comes from a job that failed validation, and the boot figure leaves out the oidc-auth plugin and psycopg2; eval row r3 measures both in production with every cap at 1.
