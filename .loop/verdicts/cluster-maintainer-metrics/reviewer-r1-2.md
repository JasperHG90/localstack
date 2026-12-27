---
type: verdict
title: 'Verdict: cluster-maintainer-metrics reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-metrics: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-27T04:32:07+00:00'
slug: cluster-maintainer-metrics
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. The counts, the address rules, the scrape targets, the boot time and the alert are right as written. Three small fixes remain: one test that does not check its row, and two places with false text. None needs a second look. Row r5 is a live check after the merge and was not judged.

## Checked

- Gates: `gate_stamp` was green on fingerprint 09db8e1f: pre_commit, cli_tests, r1, r2, r3, r4 and r7.
- r1: read `metrics.go`, `server.go` and `metrics_test.go`. The test asserts one completed and one failed task, a duration above zero, and that no question, answer or unknown caller shows. Failed runs reach `ended` with `failed`. Counts are behind a mutex. Callers start at zero, so `increase` sees the first task. Callers that are always refused are left out.
- r2: read the playbook and the test. The rule on addresses is written before the package that starts the service, and the test asserts that order, both allow lists, and that ports and names match the scrape targets.
- r3: the test reads every part of the shared rule that is not a POST. Only the agent card passes on GET.
- r4: the test compares the shipped names with those that dashboards and alerts read. The alert part is not asserted (f1). I ran the CLI tests in a scratch copy, unchanged and with two mutations of `cluster-health.json`. All three runs gave the same counts (2026 passed, 19 failed, 8 errors). The copy lacks parts of the real checkout, so it fails some tests even unchanged. The same suite is green in the worktree.
- r6 (judged by reading): searched `docs/` and `.okf/` for text on the board, who may reach it and what is watched. The node page, the monitoring page and the dated correction in ADR 0072 are right. f3 lists what was missed.
- The diagnostician's instruction uses the lowercase name and a query OpenObserve's PromQL should take. Whether the live agent then answers right is r5.
- No checklist entries were in the briefing.

## Findings

- f1: `NEW_ALERTS` checks the group, severity and pending time of `ClusterMaintainerDown`, and the generic tests check only that its query filters. `test_absence_scrape_job_missing_names_the_missing_job` does not name `cluster_maintainer`. Evaluate the query against `up` 0 and 1 for that job, as the test of `LocalModelProviderDown` does, and add the job to the required set. This can wait for no second review, because the query in the tree is right and the fix touches a test only.
- f2: the panels are "Tasks (1h)", "Failed tasks (1h)" and "Average time per task (1h)". Say what each shows, or leave the description empty. Not blocking: the text changes no number.
- f3: `agentgateway.md` should say that the board also accepts Prometheus's node. Add the two new targets to the "Metrics" list in `observability-pipeline.md`. Not blocking: plain text fixes.

## Notes

- Step for the apply, no defect in this tree: ADR 0048 has the builder count the live series before an apply that adds names, and that apply comes after the merge. It can wait until then. From the code I estimate about 100 new series (six boot times, about 16 task series and the board's own node series), against the last counts on record of 1,589 and 2,033 and a limit of 3,000. I did not measure it.
- "Nodes Up" and the averages in Cluster Overview now include the board, which follows from joining the job `node`.
- Order for the rollout: run the playbook before the applications root is applied. Otherwise `NodeDown` and `ClusterMaintainerDown` fire until it has run, which is what they are for.
- A canceled run that ends with an error counts as failed.
