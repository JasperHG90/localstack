---
type: verdict
title: 'Verdict: mlflow-oom plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of mlflow-oom: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-03T13:51:53+00:00'
slug: mlflow-oom
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds: spike 4 shows the executor engine boots at about 730 MB
with one runner and a subprocess per job, and spike 1 shows the 1536 MB ask
still places on orangepi4a. One gap could still break it. The judge cap the
plan sets bounds only three of the seven job types. Online scoring and
scheduled issue detection keep their default concurrency of 5 each, so the
"one judge job at a time" premise is false and the new cap can still be
exceeded. The fix is a revision (two more env vars, or an operator
acceptance), not a rethink.

## Checked

- R1, spike:mlflow-oom/1: stdout lists the five allocations on node 8bc24183
  (2080 MB), 1256 MB free, 488 MB left after the raise. The node total and
  reservation are carried over from mlflow-tracing/5, which the README states.
  Settled.
- R2, spike:mlflow-oom/3 and /4: the Huey runner holds 83% of a 1.64 GiB boot
  (job runner plus 7 consumers plus periodic consumer). The executor engine
  boots to 713 MiB container / 734 MB PSS with a clean "Started executor-backed
  job runner" log, and a submitted invoke_scorer job ran in one
  `_job_subproc_entry` subprocess at 202 MB peak PSS. The source half is
  settled. The cap half is settled only for one job at a time, which leads to
  p1.
- MLflow 3.18.0 source: `_executor_runner.py` (per-job-type semaphores from
  `@job(max_workers)`, startup recovery bounded by the same semaphores,
  periodic consumer always launched), the `@job` declarations in
  `genai/scorers/job.py`, `genai/discovery/job.py`, `genai/evaluation/job.py`,
  `genai/optimize/job.py`, and the defaults in `environment_variables.py`.
- `deployments/applications/services/mlflow.hcl`: the resources block (500 MHz,
  768 MB) and env block the plan changes exist as described.
  `cli/tests/test_mlflow_tracing.py` exists for eval row r1.
  `.okf/nodes/orangepi4a.md` and `.okf/components/mlflow.md` hold the old
  numbers O2 updates.
- 2.0 facts: P1/P2, G1/G2 and O1/O2 match the prose. O2's needs on O1 covers
  the docs that cite O1's memory number.

## Findings

- p1: the judge cap does not bound online scoring, scheduled issue detection
  or prompt optimization jobs under the executor engine, and the three capped
  types can still run together, so 1536 MB can be exceeded by unattended jobs.
  The premise "one judge job at a time" and O1's touches and row r1 need the
  extra caps, or the plan needs an operator acceptance that those job types
  are not in use.

## Notes

- Spike 4's per-job 202 MB is for a job that failed at scorer validation, and
  the boot figure leaves out the oidc-auth plugin and psycopg2. A real judge
  job that imports the LLM client and fetches traces may be larger. If the
  revised plan leans on running more than one job at a time, a spike should
  answer: what is the peak PSS of one successful invoke_scorer job against the
  bifrost endpoint, with `--app-name oidc-auth` and Postgres? With every cap
  at 1, eval row r3 measures this in production anyway.
- O2 mixes a cpu raise, which could ship alone, with docs that need O1. Keeping
  it a support outcome that needs O1 gives plan.split the right result, so this
  is not a finding.
