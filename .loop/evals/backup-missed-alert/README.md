---
type: eval
title: 'Eval: backup-missed-alert'
description: 'Definition of done for backup-missed-alert: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T13:02:18+00:00'
slug: backup-missed-alert
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 5f409ce4952f137a3413a3ad0480e6d76225cb59381c05e90ffb0edd6b569e59
  at: '2026-12-14T13:02:18+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: Each of backup-postgres and backup-s3 has one OpenObserve alert in deployments/applications/openobserve/alerts/: an SQL alert on the logs stream nomad that matches its job's success line and task (task = 'upload' for postgres, task = 'sync' for s3), period 1560 minutes, operator '<' threshold 1, frequency 60 minutes, silence 1440 minutes, sending to telegram.
  Fails when: either alert is missing, appears twice, or any of stream_type logs, stream_name nomad, query type sql, the success-line LIKE, the task filter, period 1560, operator '<', threshold 1, frequency 60, silence 1440 or destination telegram differs; or its SQL uses count(*) without HAVING, which always returns a row.
- r2: Each backup alert's LIKE text is a line its job actually prints: '%backup-s3: done, exit 0%' matches the echo in backup-s3.hcl with rc 0, and '%backup-postgres: done%' matches the upload task's final echo in backup-postgres.hcl but not the pgdump task's 'dump done' line.
  Fails when: an alert's marker no longer matches the echo line in its jobspec, or the postgres marker also matches the 'backup-postgres: dump done' line.
- r3: The existing alert tests and the push script still accept the alert files with the two SQL alerts in them: PromQL-only checks skip SQL alerts instead of failing on them, and the push fake creates and then leaves unchanged an SQL alert.
  Fails when: any test in test_openobserve_alerts.py fails, or no test pushes an SQL alert through the fake and sees it created once and left alone on a second run.
- r4: The Log lines query in docs/reference/gcs-backups.md matches backup lines on body text and does not filter on nomad_job, so it finds the start lines that ship without that label.
  Fails when: the doc's SQL block filters on nomad_job, or does not match both 'backup-postgres: ' and 'backup-s3: ' in body.
- r5 (judgment): .okf/nodes/ubuntu.md and .okf/components/gcs-backups.md name Nomad memory exhaustion on radxa-dragon-q6a (runs pending from 2026-12-10, four nights missed) as the reason for the move, and the gcs-backups trap about invisible failures names the two new alerts.
  Fails when: either page still gives 'the operator reported radxa had no room left' as the cause, or the trap still says no alert watches the jobs.
- r6 (judgment): After the applications root is applied, both alerts exist once each in production OpenObserve and are not firing, because today's forced runs succeeded within 26 hours.
  Fails when: either alert is missing or duplicated in production, or it is firing while a success line from the last 26 hours is in the nomad stream.
