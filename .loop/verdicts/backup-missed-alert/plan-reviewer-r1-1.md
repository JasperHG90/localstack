---
type: verdict
title: 'Verdict: backup-missed-alert plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of backup-missed-alert: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-14T12:57:25+00:00'
slug: backup-missed-alert
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spike backup-missed-alert/1 settles R1: an SQL alert with trigger `<` 1 fires on zero rows and stays quiet when a row matches. The live facts from this session settle the marker strings, since both lines reach the `nomad` stream behind a CRI prefix that `LIKE '%...%'` still matches. One risk the plan does not list could break the cluster. Two recurring 26-hour full-text scans of the `nomad` stream could overload an OpenObserve that already runs close to its memory limit. That needs measuring before build. Verdict: fail on p1.

## Checked

- R1 against the spike folder: README outcome, stdout (alert history and sink hits: rows_lt1_absent fired 4 times, rows_lt1_present stayed normal; the count(*)-without-HAVING trap is confirmed), run.json (exit 0), spike_missed.py (period 1560, frequency 1 minute, invented rows only).
- The markers against the jobspecs. `backup-s3.hcl` prints `backup-s3: done, exit $rc`, so `exit 0` means every bucket synced. `backup-postgres.hcl` prints `backup-postgres: done` only after rclone succeeds (`set -e`), and the prestart `dump done` line does not contain the substring `backup-postgres: done`. Both crons run at 02:00 and 03:00 Europe/Amsterdam, so a 26-hour window covers one night plus slack.
- A self-match risk. OpenObserve logs `start sql: ...` at info, as the spike's O2 log tail shows. That line would carry the marker into the `nomad` stream and hide a missed run. It is ruled out in production because `openobserve.hcl` sets `RUST_LOG = "warn"`.
- The `nomad_job` gap. Alloy adds `nomad_job` after the source, so early lines can lack it, as the plan says. `task` comes from the file path and is always present.
- Cost. `.okf/components/openobserve.md` (Memory) says 24-hour log searches once OOM-killed OpenObserve, and it now peaks near its 1536 MiB limit. Every alert in cluster-health.json today is a PromQL alert on a 1-minute frequency.
- Facts against prose. P1, P2 and P3 match the intent. O1 and O2 are behaviours that ship alone. O3 is support and needs O1 because it names the alert. The touches cover the files the prose names. `gcs-backups.md` line 199, its description, and `ubuntu.md` lines 60 and 117 are in the touched files. No drift test pins the `nomad_job` query in the reference page.

## Findings

- p1 (missing, blocking): the plan never measures or bounds the load of two 26-hour `LIKE` scans over the whole `nomad` stream on production OpenObserve, and it leaves the alert frequency unset. An OOM kill stops all ingest and every alert. The fix is a spike that measures the query's duration and OpenObserve's memory peak in production, alone and next to a 24-hour dashboard, optionally narrowed by `task`. Then the plan states the chosen frequency and silence.

## Notes

The unit test that O1 cites as 'checked by' cannot evaluate SQL with the existing PromQL fixture, so it will assert the alert's shape rather than run it. The live check after apply is the real evidence for O1. That is a build detail and not a finding.
