---
type: plan
title: 'Plan: backup-missed-alert'
description: Alert on Telegram when a nightly backup job has no successful run in 26 hours, and fix the backup log query and the radxa wording.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T12:46:27+00:00'
slug: backup-missed-alert
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# backup-missed-alert

<!-- This template was registered in planning. To capture an idea as a stub
instead (intent for later, promoted by the operator), write the plan with
`status: draft` in its front matter before the ticket_register tool runs.
A hand-written plan's front matter needs type: plan, title, description and
slug; the ticket_register tool fills in generated. Optional: epic, depends_on,
priority, status, strictness and blocking. -->

Relayed from: none
<!-- When this ticket carries a finding raised while building another ticket,
replace "none" with that ticket's slug and the finding, in one line (ADR 0001). -->

## Intent

From 2026-12-10 to 2026-12-14 no backup ran: each periodic child of
`backup-postgres` and `backup-s3` sat pending with the placement failure
"Dimension memory exhausted" on radxa-dragon-q6a, `prohibit_overlap` skipped
every later night, and nothing alerted. This ticket adds one OpenObserve alert
per job, in `deployments/applications/openobserve/alerts/cluster-health.json`,
that sends to Telegram when the job has not finished successfully within 26
hours. A run that fails, a run stuck pending and a night that never launches
all count as missed, because the signal is success only. It also fixes the
docs: the "Log lines" query in `docs/reference/gcs-backups.md` filters on
`nomad_job`, which a short batch job's first lines lack (spike
nomad-log-job-label/11), and `.okf/nodes/ubuntu.md` and
`.okf/components/gcs-backups.md` say "the operator reported radxa had no room
left" where the cause was Nomad memory exhaustion on radxa.

The alert is an SQL alert on the `nomad` log stream, one per job, matching
`body LIKE '%backup-s3: done, exit 0%' AND task = 'sync'` and
`body LIKE '%backup-postgres: done%' AND task = 'upload'` over a 26-hour period
with trigger `operator "<", threshold 1`, so it fires on zero rows
(spike:backup-missed-alert/1). The task filter keeps a line from another task
that quotes the text from counting as a success. Each alert runs every 60
minutes with a 1440-minute silence, so a missed backup sends one message a
day; each run costs under 0.5 s and about 30 MiB (spike:backup-missed-alert/2). A PromQL alert over Nomad's
`nomad_nomad_job_summary_complete` also works, but needs a Prometheus
remote-write change and fires about 30 hours after a success, because the
series ends at job GC, about 4 hours after the run.

Outcome that shows it worked: evaluated over the 2026-12-10 to 2026-12-14 gap
(or a window with no successful run), the alert fires for each job, and over a
26-hour window holding a successful run it does not; a Telegram message
arrives within 26 hours plus the alert's interval of a job's last success.

## Problems

- P1: No alert watches `backup-postgres` or `backup-s3`, so four nights of missed backups (runs pending on "Dimension memory exhausted") went unnoticed
- P2: The "Log lines" query in `docs/reference/gcs-backups.md` filters on `nomad_job`, which a short batch job's first lines ship without, so it misses the start lines
- P3: `.okf/nodes/ubuntu.md` and `.okf/components/gcs-backups.md` give the move's cause as "no room left" and say no alert watches the jobs, which this ticket makes wrong

## Goals

- G1: The operator hears on Telegram within a day when a nightly backup did not finish successfully, whatever the reason
- G2: The docs and knowledge say what happened and how to find every backup log line

## Outcomes

### O1: A Telegram alert fires for each backup job with no successful run in 26 hours
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/openobserve/alerts/cluster-health.json`, `cli/tests/test_openobserve_alerts.py`
- checked by: an extended `cli/tests/test_openobserve_alerts.py` asserting both alerts exist and fire on a no-success window but not on a window with a success, plus a live run of the alert query over the 2026-12-10 to 12-14 gap after apply
- seen by: operator

### O2: The gcs-backups log query matches body text instead of nomad_job
- kind: behaviour
- goal: G2
- fixes: P2
- needs: none
- touches: `docs/reference/gcs-backups.md`
- checked by: running the new query in OpenObserve and seeing the `dumping` and `syncing` start lines of the latest runs
- seen by: operator

### O3: Knowledge pages name Nomad memory exhaustion as the cause and the new alert as the watch
- kind: support
- goal: G2
- fixes: P3
- needs: O1
- touches: `.okf/nodes/ubuntu.md`, `.okf/components/gcs-backups.md`
- checked by: `kmctl check` passes and the "Failures are hard to see" trap names the alert
- seen by: nobody

## Could invalidate this plan

- R1: Neither signal works in OpenObserve Enterprise v1.2.0. Settled by spike:backup-missed-alert/1: an SQL alert on a logs stream with `operator "<", threshold 1` fires on zero matching rows and stays quiet when rows exist; `count(*)` without HAVING always returns a row and must not be used.
- R2: Each alert scans 26 hours of the `nomad` stream with an unanchored `LIKE`, and 24-hour log searches once OOM-killed OpenObserve. Settled by spike:backup-missed-alert/2: in production each query took 0.05 to 0.45 s over about 665k records and raised anon memory by at most 31 MiB, peaking at 769 MiB against the 1380 MiB bar; the `task` filter does not shrink the scan.
