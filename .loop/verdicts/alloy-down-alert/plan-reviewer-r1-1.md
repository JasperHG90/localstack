---
type: verdict
title: 'Verdict: alloy-down-alert plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of alloy-down-alert: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-02T07:50:28+00:00'
slug: alloy-down-alert
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break the plan. The query joins on the right label, its metrics already reach OpenObserve, and the absence of Alloy shows within minutes because Nomad stops exporting a stopped allocation.

## Checked

- Join label: every target of scrape job `nomad` has `instance` relabelled to the node name, and both metrics come from that scrape, so `on(instance)` matches per node. The MacBook's differing `host` label does not matter.
- Keep list: `up` and `nomad_client_allocs_memory_rss` are both kept from every job.
- Live Nomad metrics on all six nodes at 2027-01-02 07:49 UTC: each exports `nomad_client_allocs_memory_rss` with `task="alloy"`, the MacBook under job `macbook-observability`. Every running allocation was exported.
- Stopped allocations: those that ended under a minute earlier were still exported, and one that ended about four minutes earlier was not. A dead Alloy therefore does not mask the alert for long.
- PromQL: ran the query through the repo's evaluator over a node with Alloy, one without and one down. Only the node without came back, with labels `instance` and `job`, so the `{instance}` placeholder passes the label test. Its value is 1, which the required `>= 0` condition matches.
- `unless on(...)` is already used by live alerts, and `.okf/components/openobserve.md` records that it evaluates as in Prometheus.
- Outcomes, needs, fixes and touches match the prose.
- Not checked: the query against OpenObserve or Prometheus themselves, which are not reachable from this container.

## Findings

None.

## Notes

- For the builder: the fix command differs by node. `nomad job eval alloy` does nothing for hermes-macbook, whose Alloy is a task of `macbook-observability`.
- `up{job="nomad"} == 0` is what `NomadServerDown` watches. `NodeDown` watches `job="node"`. A node whose Nomad agent alone is down is still covered, by the former.
