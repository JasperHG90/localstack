---
type: verdict
title: 'Verdict: openobserve-alerts reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-alerts: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T21:56:06+00:00'
slug: openobserve-alerts
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. 32 alerts match the Grafana rules: the same names and `for`, with silence, frequency and the multi-alert and recovery flags set by severity and group. The push script follows spike 3's API facts and keeps both secrets on stdin and in a 0700 temp dir. The query rewrites keep Grafana's meaning, and the absence rules are gated correctly. I re-ran the stamp: green. The live budget recount fits. Two non-blocking findings remain: stale keep-list wording in three pages (f1), and a pre-apply check that OpenObserve's engine accepts `unless`/`on()` (f2).

## Checked

- **gate_stamp openobserve-alerts:** green. pre_commit and cli_tests passed, and r1 to r10 all exited 0 (r6 ran 160 tests, r10 ran 1,398).
- **Script** (scripts/openobserve_push_alerts.sh), read in full:
  - The template is pushed before the destination, each by name: POST when missing, PUT when it differs.
  - Each alert is found by exact name in the substring search. One match gets the leaf-and-list-length diff and a PUT only on a difference. Two matches exit 1.
  - `fill` exits the script itself, since it runs outside command substitution.
  - The root login reaches curl via `-K -`. Bodies go in via `@file`. curl -fsS errors do not echo the URL.
- **Terraform:** `terraform_data.openobserve_alerts` copies the dashboards resource: timestamp trigger, depends on nomad_job.openobserve, the same Vault mount and root secret name. The telegram path and field `bot_token` match grafana.hcl:354 and infrastructure services.tf:746. No new .tf file.
  - The new `telegram_alert_chat_id` variable has no default, so it must be set in vars/prod.tfvars. That is deliberate, the same as `bifrost_unmonitored_keys`. The example file and monitoring.md "Where alerts go" both tell the operator to set it, and a missing value stops the plan before anything is pushed. So it is not a defect.
- **Queries:** checked against alert-rules.yaml one by one.
  - The OpenVikingNotReady split into four mins joined by `or` is equivalent to min over the union.
  - OpenVikingRerankFallback's used+fallback sum is equivalent to the `__name__` regex.
  - OpenObserveTraceIngestFailing's `(R>0) unless on() (T>0) or on() (E>0)` keeps the `or vector(0)` behavior when T is absent.
  - The absence gate uses 5m against the rules' 6m.
  - Every query filters, so `>= 0` catches the 0 from `up == 0`.
- **Eval rows:**
  - r3: the test asserts the exact template body, the URL placeholder and no parse_mode or {rows}.
  - r5: the parametrized test compares each alert with its Grafana rule.
  - r6: the description test checks that 80% of Grafana's words survive, the forbidden characters, and labels against firing_labels from the evaluator. The PromQL test checks for lowercase names and no bool or `__name__`.
  - r7: the test feeds all three cases, plus extras.
  - r2 and r8: the fake API logs argv for vault, ssh and curl. It refuses a second POST, mints ids, adds server fields, and the tests assert that nothing is written on the second run.
  - r9: the tests assert PrometheusDown's exact form, the gate, and quiet-while-absent.
  - None of these tests asserts a constant or mocks away the thing under test.
- **r10:** kmctl check passes in the stamp. ADR 0050 is a draft that relates to 0046 and 0048 and does not supersede 0047. Per the caller, 0048 is the record that supersedes 0047, and it says the keep list covers dashboards and alerts in one keep rule. openobserve.md, observability-pipeline.md and monitoring.md "Where alerts go" now say OpenObserve sends alerts.
- **r11, pre-apply judgment:**
  - From orangepi4a, `curl https://api.telegram.org/` returned 302 just now.
  - I rebuilt the count from prometheus.hcl's keep regex: the sum of count() per alternative is 2,184, and the le drop removes 603, so the rule keeps 1,581 live series. The author measured 1,589. Both are under 3,000, and no rule stays in Grafana for budget.
- **r12:** left for after the apply, as briefed.
- **Rules:**
  - No client data.
  - The comments are the file header and the trap list.
  - The plain-language and terraform-file-layout rules hold.

## Findings

- **f1 (docs, non-blocking):** monitoring.md:202, openobserve.md:73 and architecture/cluster-c4.md:77 still say the keep list holds only what dashboards chart or query. monitoring.md:61-63 sends retrieval-quality alert readers only to alert-rules.yaml. These are wording fixes.
- **f2 (hardening, non-blocking):**
  - `unless`, `or on()` and `unless on()` were never run in OpenObserve's engine, and three alerts depend on them. A query error would leave those alerts silent, and r12's "no ScrapeJobMissing or HAProxyDown" would read that as success.
  - The no-PUT diff was spiked only on SQL alerts.
  - Run the 32 queries through OpenObserve's query API at apply time and confirm the second apply updates nothing. Record both in the r12 evidence.

## Notes

haproxy_frontend_http_responses_total appears twice in the keep regex. That was there before this change, and the duplicate test ignores it because it parses differently.
