---
type: verdict
title: 'Verdict: openobserve-service-dashboards reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-service-dashboards: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T20:43:45+00:00'
slug: openobserve-service-dashboards
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. There is one keep over `[__name__, job]`, followed by an `le` drop that leaves exactly `+Inf` and six bounds on the two wide histograms. The nine v8 dashboards follow the curation table. The push script fills in the Bifrost placeholder without putting the value on a command line. Draft ADR 0048 supersedes 0047. The live count is under budget. Gates are green on my own stamp. One finding: an unquoted bash replacement (hardening, not blocking).

## Checked

- Gates: I ran `gate_stamp openobserve-service-dashboards` myself. Fingerprint e30930ce…, green: true. pre_commit and cli_tests pass. Rows r1 to r8 pass (r1 7 tests, r2 2, r4 7, r5 3, r6 36, r7 27, r8 1147 tests and kmctl check).
- r1: the tests parse `write_relabel_configs` as YAML. They require exactly one keep, over `[__name__, job]`. They rebuild the regex from `(names);job` pairs and refuse anything else. They pin `embark` for the two HTTP names and one job in {postgres, postgres-exporter} for every `pg_*` name, and they check that the drop comes after the keep, over `[__name__, le]`. They also check that the drop names only the two histograms, keeps exactly the expected seven bounds from the live bound sets, and leaves other histograms whole. Each of these assertions fails when the matching `fails_when` case is broken.
- r2: the set of lowercased kept names equals the names charted across all twelve dashboards. The remote_write test in test_openobserve.py now reads names out of the `(…);` groups in Prometheus's case.
- r3: ADR 0048 is a draft. Its rule covers dashboard panels and alert rules, the 3,000-series budget, job scoping and `le` thinning. ADR 0047 has only status deprecated, a Corrections line and the index note, which is what supersede writes.
- r4/r5: the push tests run the real script against the fake API. They check that the stored query holds the value, that a second push sends no PUT, that neither key appears in argv.jsonl, stdout or stderr, and that the script refuses when the placeholder is present and the value is unset. The provisioner passes the value through `environment`, and the `command` join does not contain it. The variable is declared in variables.tf and shown in prod.tfvars.example. The git-ignored prod.tfvars holds it, and `git check-ignore` confirms the file is ignored.
- r6/r7: I compared every Grafana Prometheus panel with the OpenObserve file for nats, ingress, bifrost, retrieval-quality and postgres. Each dropped panel is quoted with a reason, and the kept queries match Grafana's with the `$var` filters removed. Ingress "Backends down" now reads `count(haproxy_backend_status{state="UP"} == 0) or vector(0)`. Live Prometheus shows the metric has `state` UP and DOWN series (13 each), so this fixes Grafana's `sum(... == 0)`, which always read 0. No panel charts a name from NO_LIVE_SERIES. The Embark and Services descriptions say "stay empty until".
- r9 (judgment, pre-apply count): the builder counted **2,033 series, 78 names, 1,320 removed by the le drop** at 2026-12-09 20:28 UTC with the exact keep and drop regexes. No name was trimmed. I re-ran /tmp/oosd/count_live.py read-only against the worktree's prometheus.hcl: keep=y and drop unset gave 1,501, and 603 were dropped. Bifrost's bucket series fell from about 1,144 to 66 since the builder's count, probably a restart. To cover churn, I also counted every series alive in the last 24 hours (last_over_time subquery [1d:5m], same regexes): **2,285 kept, 1,371 dropped**. Every count is at or under 3,000. The builder's 1,320 dropped equals the plan's expected 780 + 540, which confirms the drop regex matches the live `le` spelling. The count uses `label_join` on name and job with ";" and an anchored `label_replace`, the same semantics as Prometheus relabelling.
- r10, r11: post-apply, not yet checkable. Deferred until after the applications apply.
- Consistency: openobserve.md, summary.md, monitoring.md and the prometheus.hcl comment agree with the code: job scoping, the postgres job, seven bounds, and the need to set the variable in both roots. `terraform_data.openobserve_dashboards` still has `triggers_replace = timestamp()`.

## Findings

- f1 (hardening, not blocking): the replacement in `${body//"$placeholder"/$BIFROST_UNMONITORED_KEYS}` is unquoted, so on bash 5.2 an `&` in the value expands to the placeholder text. I reproduced this locally on bash 5.2.21. Terraform's `replace()` in the infrastructure root inserts the value literally. Real key names are unlikely to contain `&`, but quoting the expansion makes both roots behave the same.

## Notes

- The NATS "JetStream streams" table drops Grafana's first_seq, last_seq and consumer_count columns, and its description does not say so. The plan's curation table does list them as left out. The Bifrost description, by contrast, names its dropped cost column.
- ADR 0048 says views SHOULD filter on the scoped job. The PostgreSQL panels do not filter on `job="postgres"`, which is harmless because only that job reaches OpenObserve.
- Bifrost's series count swings with restarts and model use. ADR 0048 already accepts that risk.
