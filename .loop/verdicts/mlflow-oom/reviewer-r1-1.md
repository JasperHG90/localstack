---
type: verdict
title: 'Verdict: mlflow-oom reviewer round 1'
description: 'reviewer verdict for round 1 of mlflow-oom: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-03T19:14:22+00:00'
slug: mlflow-oom
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. The mlflow jobspec opts into the executor
engine, caps the three job-type worker variables at 1, and raises the ask to
1000 MHz and 1536 MB. The MLflow 3.18.0 source confirms the claims in the
jobspec comment and in the bundle. The tests assert row r1's fails_when, and
the gates pass. Nothing blocks.

## Checked

- Gates: `loopctl gate stamp` was denied by the permission classifier in this
  session, so I ran its commands myself from the worktree. `just pre_commit`
  passed every hook. `uv run --directory cli pytest -q` gave 915 passed.
  `kmctl check` gave "all checks passed".
  `uv run --directory cli pytest tests/test_mlflow_tracing.py -q` gave 41
  passed. The implementer's stamp f7705081 is green with the same counts.
- Row r1: `test_jobs_run_on_the_executor_engine` and the parametrized
  `test_each_job_type_runs_one_at_a_time` check exact values in the jobspec's
  only `env` block through `_env_block`. A missing variable gives None and a
  wrong value fails the check. `test_resources_fit_the_executor_engine`
  compares the only `resources` block (line 227, one task) to
  `{"cpu": "1000", "memory": "1536"}` exactly. Each part of fails_when is
  covered.
- Row r2: covered by the gate runs above.
- Row r3 (judgment): it can only be judged after the apply. The change sets it
  up. The source path is sound: `get_job_execution_engine` accepts
  "executor" (server/jobs/utils.py:808), and `_launch_executor_runner` passes
  os.environ to the runner, so the `@job(max_workers=...)` values read at
  import time pick up the caps. The executor bounds each job name by a
  semaphore sized to that max_workers (_executor_runner.py:329-418). The
  three variables cover invoke_scorer, invoke_issue_detection,
  invoke_genai_evaluate, the two online scorer jobs and
  scheduled_issue_detection. optimize_prompts is fixed, as the plan says.
  The jobspec comment says the runner still starts the Huey periodic consumer
  whatever MLFLOW_SERVER_JOB_ENABLE_PERIODIC_TASKS says. That holds:
  `_executor_runner.main` calls `_launch_periodic_tasks_consumer`
  unconditionally, and only `_job_runner.py` reads the flag. The executor
  recovers orphaned jobs to PENDING (_executor_runner.py ~1020), which
  backs "unfinished jobs run again at every boot". The image is
  `mlflow:v3.18.0-2` (services.tf:617), the version of the source I checked.
- Consistency: the trap bullet and evidence lines in .okf/components/mlflow.md
  and the resources row in .okf/nodes/orangepi4a.md match the jobspec and the
  spike figures in the plan. A grep found no other doc that still gives 768 MB
  or 500 MHz for mlflow. The jobspec comment records a cause and measurements
  that the code cannot carry, so it meets minimal-comments. No client data.
- No checklist lines were printed for this round.

## Findings

None.

## Notes

The 1536 MB headroom rests on a boot figure that leaves out the oidc-auth
plugin and psycopg2, and on a per-job figure from a job that failed
validation. The plan names both as limits, and row r3 measures them in
production. The operator should watch the first real judge run with r3 in
mind.
