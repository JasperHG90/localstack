---
type: eval
title: 'Eval: mlflow-oom'
description: 'Definition of done for mlflow-oom: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-03T19:05:26+00:00'
slug: mlflow-oom
signoff:
  signer: delegated:jasperginn@gmail.com/implementer
  hash: e03e5a23dcf5767700da6afd7cbcd8067776ec2843f60e607a14da505fad8d08
  at: '2026-12-03T19:05:26+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the mlflow jobspec sets MLFLOW_SERVER_JOB_EXECUTION_ENGINE to executor and MLFLOW_SERVER_JUDGE_INVOKE_MAX_WORKERS, MLFLOW_SERVER_ONLINE_SCORING_MAX_WORKERS and MLFLOW_SERVER_SCHEDULED_ISSUE_DETECTION_MAX_WORKERS to 1, and its resources ask 1000 MHz cpu and 1536 MB memory
  Fails when: any of the four variables is missing or holds another value, or cpu is not 1000 or memory is not 1536
- r2: repo hooks, the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r3 (judgment): 24 h after the apply, the mlflow alloc is running with no OOM-killer event, memory below 1536 MiB, and a judge run started from the UI completes
  Fails when: the alloc shows a 'killed by OOM killer' event, memory sits at the cap, or the judge run does not complete
