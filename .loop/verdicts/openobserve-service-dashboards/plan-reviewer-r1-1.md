---
type: verdict
title: 'Verdict: openobserve-service-dashboards plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-service-dashboards: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T20:16:53+00:00'
slug: openobserve-service-dashboards
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. Spike 1 settles R2: rule C counts 2,197 live series, under 3,000, with `pg_*` scoping to save more. Spike 4 settles R1: all 16 PromQL constructs matched Prometheus through the production keep and `le` drop, a test the earlier spike 2 could not finish because its Prometheus disk filled. The facts match the prose. One gap is open. O1 edits accepted ADR 0047 without saying how, while the ticket changes the rule that ADR records. The sibling openobserve-alerts also plans to supersede it.

## Checked

- Spike 1 (README, outcome): counted live with keep by name only (4,828), then with embark job scoping (3,517), then with `le` thinning (2,197). It also lists the 10 names with no live series and the duplicate `pg_*` scrape jobs. The plan handles every no-live-series name: each panel is dropped with a reason, or kept as a Nomad event-only metric.
- Spike 4 (README and `files/spike_r1.py`): Prometheus v3.2.1 remote-writes through `write_relabel_configs` with a keep on `[__name__]` and a drop on `[__name__, le]`, into Enterprise v1.2.0. Instant and range results agree. The `[__name__, job]` keep shape was not part of that run (see Notes).
- `prometheus.hcl`: the current single keep on `__name__` has 26 names. `cli/tests/test_openobserve_dashboards.py`: `_keep_list` regex, `METRICS_DASHBOARDS`, and the twin-or-reason test, which filters panels on `datasource.type == "prometheus"`. All nine Grafana files set that type per panel, and the Loki and Tempo panels fall out as the split intends. None of the titles collide with the existing OpenObserve titles (Cluster Overview, Nomad, OpenViking traces, SeaweedFS).
- Bifrost placeholder: the infrastructure root fills it in with `replace()` in `services.tf:737` from `var.bifrost_unmonitored_keys`. The applications `vars/prod.tfvars` exists. The push script's compare-then-PUT logic works on any file, as long as the script substitutes into a temp copy before it compares.
- OpenObserve retention is 30 days, so the `[14d]` windows fill in over time.
- Facts against prose: P1 to P3, G1 and G2, and O1 to O3 match the prose. O3 is the only behaviour outcome and needs O1 and O2. Both of those are support outcomes and cannot ship alone.
- ADR 0047 (stable, verified by the operator) and the openobserve-alerts plan's lines 121-170 and its O1: that plan writes a draft superseding 0047's keep-list rule and takes this ticket's budget as given.

## Findings

- p1: O1 lists `.okf/decisions/0047-...md` in touches, but the plan never says what that change is. The budget, the job-scoped keeps and the `le` thinning change how a metric gets added, and no test enforces the budget, so they meet the decision-record bar. Accepted records may not be rewritten. The plan should say whether it writes a draft superseding record or only a dated Corrections line, and how that fits with the superseding draft openobserve-alerts already plans for the same ADR, so the two tickets do not produce competing records.

## Notes

- The `[__name__, job]` keep and the second keep it implies have never run through Prometheus. Two keep rules in a row AND together, and Prometheus's RE2 has no negative lookahead. So the scoped keep must also list every unscoped name, for example `(?:a|b|...);.*|(?:http_requests_total|http_request_duration_seconds_bucket);embark|(?:pg_...);postgres`, or replace the name keep entirely. A bad second keep would quietly drop the unscoped names. The parser test, together with the pre-apply count, should catch that if the count runs the rule's real regex over `{__name__}`;`{job}` and not separate PromQL selectors. This is a build detail, not a finding.
- If the memory check forces a higher limit, the change lands in `deployments/applications/services/openobserve.hcl`, which no outcome's touches list names. The change happens only if the check fails.
