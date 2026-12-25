---
type: verdict
title: 'Verdict: mlflow-oom plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of mlflow-oom: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-03T13:53:32+00:00'
slug: mlflow-oom
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

No open risk could break the plan. The round-1 finding is resolved: the three
env vars now cover all six job types this lab can start, and each sets the
`@job(max_workers)` value that the executor runner turns into a per-type
semaphore (`_executor_runner.py:329-334`).

## Checked

- MLflow 3.18.0 source. There are seven `@job` declarations: invoke_scorer,
  invoke_genai_evaluate and invoke_issue_detection (JUDGE_INVOKE),
  online trace and session scorers (ONLINE_SCORING), scheduled_issue_detection
  (SCHEDULED_ISSUE_DETECTION), and optimize_prompts (fixed). This matches the
  plan's "six plus optimize_prompts". The decorators read the env vars when
  the module is imported in the runner, and the runner gets them from the
  task env.
- The executor runner always starts the Huey periodic consumer
  (`_executor_runner.py:1038`), as the plan says. Spike 4's 730 MB boot figure
  includes it.
- R1 (spike 1) and R2 (spikes 3 and 4) are settled as they were in round 1.
  Spike 2 was a broken run that its own outcome marks superseded, and the
  plan does not cite it.
- Eval row r1 asserts all four variables plus cpu and memory. Row r3 covers
  the measured gaps: the oidc-auth plugin, psycopg2, and a real judge job.
- 2.0 facts: O1 touches now name the two added variables, and O1/O2,
  P1/P2 and G1/G2 still match the prose.

## Findings

- p1 (resolved): the online-scoring and scheduled-detection caps are now set to 1, so every job type this lab can start is capped. Cross-type overlap is stated in the plan and r3 measures it.

## Notes

- The front-matter description still says "one judge job at a time". The
  Intent and O1 say "one job of each type", which is accurate. This is a
  wording point, not a finding.
