---
type: verdict
title: 'Verdict: bifrost-genai-traces reviewer round 1'
description: 'reviewer verdict for round 1 of bifrost-genai-traces: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T20:20:04+00:00'
slug: bifrost-genai-traces
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. Bifrost's config.json heredoc gains one `otel` plugins entry: enabled, gRPC to Alloy's loopback receiver on 127.0.0.1:4319, service_name bifrost, trace_type genai_extension. It also sets the span filter and root-content settings the builder measured. The test pins every field r1 names, and all gates are green. One non-blocking docs gap: the span-count and token paragraph cites no recorded evidence, and it reads against spike 1's wording.

## Checked

- Diff of the staged tree against the merge base with main: five files (bifrost.hcl, the new cli/tests/test_bifrost_otel.py, and three .okf component pages). I read each one in full where it changed. The JSON in the heredoc is valid, with no new `${}` interpolation and no Nomad `{{` template syntax. `network_mode = "host"` is still at bifrost.hcl:41. Alloy's receiver at deployments/infrastructure/services/alloy.hcl:165 is `127.0.0.1:4319`, which matches.
- I ran gate_stamp bifrost-genai-traces myself. green: true, fingerprint f1dfad3c…. pre_commit exit 0, cli_tests exit 0, r1 exit 0 (3 tests), r2 exit 0 (1073 tests, kmctl check passed).
- r1 against its fails_when: `_otel()` asserts exactly one otel entry, so a missing entry fails. `enabled is True`, protocol, collector_url, service_name and trace_type are each asserted. The host-network regex matches only line 41, because no comment contains that string. Each listed break would fail the test. `_config()` picks the first heredoc that starts with `{\n`, which is config.json. The other heredoc, at line 66, is not JSON.
- r2: openobserve.md says to turn the plugin off with `"enabled": false` and re-apply, and that deleting the entry does not turn it off. This matches spike 4 phases C and D.
- r3 is a post-apply judgment row. It is pending, not failed, because Terraform is not applied in this ticket.
- Consistency: the bifrost.md and observability-pipeline.md pointers agree with the jobspec. The jobspec comment sits outside the heredoc but inside the jobspec, so it re-registers the job, which is intended. The Postgres config store claim matches `config_store.type = postgres`. I grepped the new text for client data and found none.

## Findings

- f1 (docs, non-blocking): the third paragraph of the new section in .okf/components/openobserve.md gives span counts and token results from a local run that is recorded in no spike. Spike 1 says both the root and the generation span carry `gen_ai_operation_name` and tokens. The builder's explanation, that OpenObserve adds them to the root span at ingest, may well be right, since spike 1 looked at the spans after OpenObserve ingested them. As written, though, the two pages read as contradicting each other, and a reader has nothing to check the claim against. Cite a recorded spike, or add one clause that ties spike 1's observation to OpenObserve's ingest.

## Notes

The jobspec comment says the filter drops "the 24 plugin.* hook spans per call". That count comes from a local setup with fewer plugins than production, where governance and routing are on, so the production count may differ. The filter drops them all either way. r3's post-apply record should note the real count.
