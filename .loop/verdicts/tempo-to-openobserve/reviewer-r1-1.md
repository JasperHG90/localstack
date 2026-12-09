---
type: verdict
title: 'Verdict: tempo-to-openobserve reviewer round 1'
description: 'reviewer verdict for round 1 of tempo-to-openobserve: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T14:34:22+00:00'
slug: tempo-to-openobserve
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

Most of the change is sound. The OpenViking endpoint and its guard, the dashboard file and its SQL, the push script with its tests, the terraform_data, the scrape job and the alert all hold up. The log-to-trace link (O3) is still broken, though. The triple-dollar escaping misses that Nomad's HCL2 parser also unescapes `$${` in the jobspec heredoc, so Grafana receives `${__value.raw}` and expands it to an empty string, the same failure as the old Tempo links. The r3 test misses this for the same reason. This needs a fix and a second look.

## Checked

- Gates: I ran `gate_stamp tempo-to-openobserve` and the stamp is green (fingerprint 300bae08…). pre_commit and cli_tests passed, r1 passed 10 tests, r2 24, r3 3, r4 5, and r5 exited 0 (just pre_commit, the full CLI suite and kmctl check).
- The escaping chain, run for real. I put a jobspec heredoc holding `$$${__value.raw}` and `$${__value.raw}` through Terraform `templatefile` in /tmp/rvtpl, then through `nomad job run -output` (Nomad v2.0.4, offline). templatefile gave `$${__value.raw}` and `${__value.raw}`. The `EmbeddedTmpl` Nomad would submit holds `${__value.raw}` for both. The new URL arrives at Grafana exactly as the old one did. Grafana's interpolateValue only leaves the variable alone when it receives `$${...}`, which takes four dollars in the source. That is f1.
- r1: `test_check_openviking_config.py` checks the committed endpoint and refuses `192.168.2.47:4317`, other loopback ports, another node's 4319 and an empty endpoint. The guard now uses `!=` rather than a substring match. It is a real test.
- r2: I read `test_openobserve_dashboards.py` in full. The fake API refuses a PUT with no hash or a stale one, logs argv to check for secrets, and tests create, folder reuse, leave-alone, replace with hash, restoring a UI-added panel, exact title, refusing duplicates, two runs giving the same hash, the bounded health wait and closing the tunnel. The SQL tests pin stream_type traces, the CAST on averages and the p95. I compared the five panels with Grafana `openviking.json` panels 80–84 and they match (fuse_keywords and diversify outcome counts, `ov_postgres.%` p95 by name, keyword_hits avg, `search_by_vector` rows avg). The `same` jq is new and was not spiked: spike 4 PUT on every push. If the server rewrites any leaf the file sets, every apply will PUT. Only r6 can show that.
- r3: read in full. It is weaker than the pipeline it models (f2).
- r4: the scrape job targets 192.168.2.29:5080 with no auth, and the firewall at `deployments/applications/services.tf:65` admits .47. The rule's PromQL precedence is right (`*` binds before `+`), and every operand has no labels, so they match. Routing goes through the policy to telegram-default, and TempoTracesDropped and ScrapeJobMissing are kept. Nothing in the repo confirms the metric names `zo_ingest_records{stream_type}` and `zo_ingest_errors`. r6's alert preview has to show them.
- Consistency: services.tf keeps one file per subsystem, as the plan says. The push script keeps the root login on stdin like the mint script. The ADR 0046 draft, openobserve.md, observability-pipeline.md, monitoring.md, openviking.md, ubuntu.md, summary.md and the C4 text agree with the code, apart from the escaping claim (f1) and the how-to fallback (f3). I found no client data.

## Findings

- f1 (bug, blocking): In `grafana.hcl` lines 162 and 170, `$$${...}` becomes `${...}` once templatefile and Nomad's HCL2 have both run, so Grafana empties it. The fix is `$$$${__value.raw}`, `$$$${__from}` and `$$$${__to}`. The new comment above derivedFields and the paragraph in `.okf/components/observability-pipeline.md` ("Each variable in that URL carries three dollars…") need the same correction: three passes, four dollars.
- f2 (test-mismatch, blocking): `_templatefile` plus `_grafana_provisioning` leaves out the Nomad HCL2 unescape of `$${` to `${`, so r3 passes on a broken URL. Add that step to the model, or render the heredoc with `nomad job run -output` when it is available. The test should fail on the current tree.
- f3 (docs, not blocking): `send-python-traces-to-tempo.md` step 2 still sends bridge-networked tasks to `http://192.168.2.47:4317`, which skips OpenObserve. Say so, or drop the advice.

## Notes

The leave-alone comparison in the push script is tested only against the fake. Watch the second-apply hash in r6.
