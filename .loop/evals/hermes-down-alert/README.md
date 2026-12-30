---
type: eval
title: 'Eval: hermes-down-alert'
description: 'Definition of done for hermes-down-alert: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:58:33+00:00'
slug: hermes-down-alert
signoff:
  signer: delegated:jasperginn@gmail.com/claude
  hash: 7adaf86dc1d3329c8efe00206f107f4b9af0497cff110fc78267f97c450d70d7
  at: '2026-12-30T19:58:33+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The alert HermesDown fires once for each group of the jobs hermes and hermes-runtime that has no running allocation, and for no other job.
  Fails when: The new test fails. It runs HermesDown's query from cluster-health.json with `evaluate` on samples of nomad_nomad_job_summary_running that carry exported_job and task_group: hermes/hermes, hermes/tunnel and hermes-runtime/runtime. With any one of the three at 0 and the others at 1, also when only tunnel is at 0, the query does not return exactly one series, with that exported_job and task_group; or not three with all at 0. Or it returns a series when all three are at 1 and another job, such as openviking, is at 0. Or the description does not name both {exported_job} and {task_group}.
- r2: HermesDown waits five minutes, is critical and goes to the destination telegram.
  Fails when: The existing test has no case HermesDown, or that case fails. NEW_ALERTS must hold HermesDown as ("cluster-health", "critical", "5m"), and the alert in cluster-health.json must have pending_period_sec 300, silence 30 (that of a critical alert) and destinations exactly ["telegram"].
- r3: Prometheus passes nomad_nomad_job_summary_running on to OpenObserve through the one keep rule of ADR 0048.
  Fails when: The new test, test_keep_list_sends_nomads_running_allocations, fails: the keep rule of write_relabel_configs in prometheus.yml does not hold nomad_nomad_job_summary_running with the job `.*`. Or one of the existing shape checks run beside it fails: there is more than one keep rule, or it does not look at exactly [__name__, job]; the keep list differs from the names the dashboards and alerts query; another unscoped name is no longer kept from every job; or the one drop rule is not on [__name__, le] for the SeaweedFS buckets only.
- r4: SOUL.md tells Hermes how to click and fill in forms on the web.
  Fails when: The new test fails: no single line of deployments/applications/services/hermes/SOUL.md holds all of `/opt/browser/bin/python`, `/usr/bin/chromium`, `--no-sandbox`, the word Playwright, and the words click, fill and form.
- r5 (judgment): On the live cluster the metric reaches OpenObserve, HermesDown is there and quiet, and Hermes fills in a web form.
  Fails when: The builder's record of the live run lacks, or shows failing, any of: a query to OpenObserve that returns a recent sample of nomad_nomad_job_summary_running with value 1 for each of the three groups, hermes and tunnel of the job hermes and runtime of the job hermes-runtime; OpenObserve's own alert list with HermesDown present once, enabled and not firing while the three groups run; and a request to the running Hermes gateway to fill in and submit a form on a public test page, without the request naming the interpreter, Chromium or Playwright, with an answer that shows the page received the values. The row does not ask for the Mac to be switched off, a job to be stopped, or a Telegram message to arrive.
