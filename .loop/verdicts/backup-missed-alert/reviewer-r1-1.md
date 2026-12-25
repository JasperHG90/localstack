---
type: verdict
title: 'Verdict: backup-missed-alert reviewer round 1'
description: 'reviewer verdict for round 1 of backup-missed-alert: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-14T13:20:16+00:00'
slug: backup-missed-alert
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan intends. Two SQL log alerts on the `nomad` stream fire when a backup job's success line is missing for 26 hours. The tests pin each alert's settings and tie each LIKE text to the echo in its jobspec, the doc query no longer filters on `nomad_job`, and the knowledge pages give memory exhaustion as the cause. The gates are green. One wording slip in the OpenObserve component page does not block. r6 is a check to run after apply, so it cannot be judged yet. Everything else holds.

## Checked

- gate_stamp backup-missed-alert (I ran it myself): green. pre_commit exit 0 (it includes kmctl-check), cli_tests exit 0, r1 8 passed, r2 2 passed, r3 236 passed, r4 1 passed.
- Correctness. In backup-postgres.hcl the upload task runs under `set -e` and prints `backup-postgres: done` only after rclone succeeds. The pgdump task prints `backup-postgres: dump done, ...`, which `%backup-postgres: done%` does not match. backup-s3.hcl prints `backup-s3: done, exit $rc`, so the marker matches only rc 0. Alloy's discovery.relabel (alloy.hcl:166-171) takes `task` from the log file path, so the label is on every line, including the first lines of a short run that lack `nomad_job`. The task filter therefore cannot drop a success line. scripts/openobserve_push_alerts.sh globs `*.json` and skips only telegram.json, so it picks up backups.json without any Terraform change, because terraform_data uses a timestamp trigger. The alert's shape matches cluster-health.json. Period 1560 means 26 h in minutes, which spike 1 confirmed. The trigger `<` 1 is as spike 1 measured. Spike 2 measured the cost.
- Plan deviation. The plan put the alerts in cluster-health.json, and the build uses a new backups.json. The signed r1 says only "in deployments/applications/openobserve/alerts/", and a separate file keeps the PromQL-only group tests unchanged, so the deviation is fine. test_every_rule_but_tempos_has_exactly_one_alert still fails if a backup alert is copied into cluster-health.json or retrieval-quality.json.
- r1: test_backup_missed_alert_fires_on_no_success_line_in_26_hours asserts stream_type, stream_name, the sql type, the LIKE, the task filter, period, operator, threshold, frequency, silence and the telegram destination. _backup_alerts rejects duplicate names, and the one-per-job test rejects a missing alert. The count-without-HAVING test is conditional, which is right because the row asks for exactly that. The row's fails_when is asserted.
- r2: _alert_marker reads the LIKE text and the task from the JSON. _echoes swaps `$rc` for 0. The postgres test also checks that no other task's echoes contain the marker, so it would catch a match on 'dump done'.
- r3: the full file passes. test_push_backup_missed_sql_alerts_once_then_leaves_them_alone POSTs both alerts once, then sees no write to /api/ on the second run.
- r4: test_log_lines_query_matches_body_not_nomad_job pulls the SQL block under "## Log lines" and asserts there is no `nomad_job` and that both body LIKEs are present.
- r5 (judgment): pass. .okf/nodes/ubuntu.md now says Nomad had no memory left on radxa and that runs from 2026-12-10 sat pending on "Dimension memory exhausted". .okf/components/gcs-backups.md says the same, adds that four nights were missed, and its trap now names BackupPostgresMissed and BackupS3Missed. The "no room left" wording is gone from both pages, and so is "no alert watches" (in the description, the index line and the ubuntu.md failure list).
- r6 (judgment): not judged. It needs the applications root applied and the production alert list read, so it stays open for the post-apply check.
- Other edits. The dashboards keep-list test now skips non-PromQL alerts, which is right. Adding the deck to the history lists of the loki, tempo and memex tests is reasonable for an operator-written retrospective. docs/reference/gcs-backups.md's new Alerts section matches the JSON.

## Findings

- f1 (docs, non-blocking): in .okf/components/openobserve.md, "Cluster alerts are OpenObserve PromQL alerts" opens the Alerts section, and the traps list says "critical alerts repeat after 30 minutes". backups.json now holds SQL alerts tagged critical that use a 1440-minute silence. A one-line rewording fixes both, for example "Most cluster alerts are PromQL" and naming the backup alerts as the exception to the 30-minute repeat.

## Notes

The uniqueness check for r1 covers backups.json and the two group files, but not some future fourth file. That is acceptable for now.
