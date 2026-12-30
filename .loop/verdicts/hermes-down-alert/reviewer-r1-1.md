---
type: verdict
title: 'Verdict: hermes-down-alert reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-down-alert: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T20:48:10+00:00'
slug: hermes-down-alert
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The alert, the keep rule and the SOUL.md line do what the plan says. The gates and all rows are green, and the live record meets r5. Two knowledge pages outside the diff now say something false. Both are plain text fixes that need no second look.

## Checked

- Gates: my own `gate_stamp` is green for `pre_commit`, `cli_tests` and r1 to r4.
- r1: the test runs the real query from cluster-health.json. It tries each group at 0 alone, all at 0, and none at 0 with openviking at 0, and it checks both label names in the description. The group names match hermes.hcl and hermes-runtime.hcl.
- r2: the case HermesDown exists, and the test checks 300 seconds, silence 30 and the destination telegram. The JSON has the same shape as ClusterMaintainerDown.
- r3: the test parses the one keep rule and wants the job `.*` for the metric. In the diff the rule changes by that one name only.
- r4: the test wants all the words on one line. The paths match the runtime's Dockerfile and `browse`.
- r5 (judgment): spike 2 shows value 1 for each of the three groups, and HermesDown once, enabled and never satisfied. The query's `age 0 s` is the evaluation time of an instant query, so it shows that the series is live within the lookback, not the exact age of the sample. Spike 3 shows the submitted name, size and comment coming back from httpbin, and the request names no interpreter, browser or library. I judged the saved output and did not query the cluster.
- Spike 1 supports the claim that the count falls to 0 when the Mac is gone, and that deployments stay under five minutes.
- The log name in the description matches launchagent.plist.j2.

## Findings

- f1: `.okf/components/openobserve.md` lines 996 to 999 count "29 alerts in all" and "nine that came after". The two files now hold 27 and 3. Make it 30 and ten, and name HermesDown beside the others.
- f2: ADR 0079 line 73 says nobody is told when the tunnel is down. CLAUDE.md asks for a dated line under `## Corrections` when a fact in an accepted record goes stale. Leave the original text as it is.

## Notes

- By reading, not tried: a group that keeps crashing and restarting may count as running in some samples. Each such sample would restart the five minutes, so the alert could stay quiet. An example is the tunnel's ssh while radxa is unreachable. The plan asks only for a group that has had none for five minutes, so this is not a finding. The line for f2 should not promise more than that.
