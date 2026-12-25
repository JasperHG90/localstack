---
type: verdict
title: 'Verdict: openobserve-log-trace-links plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-log-trace-links: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-10T06:11:30+00:00'
slug: openobserve-log-trace-links
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The plan should work as written. Both risks it lists are settled by spikes that ran the planned pieces on the pinned versions: Alloy v1.19.2 and OpenObserve Enterprise v1.2.0. The 2.0 facts match the prose. I found no unlisted risk that would break the approach.

## Checked

- R2, spike:openobserve-log-trace-links/1. Alloy took the real `nomad_alloc` file source from `alloy.hcl` and fanned it out three ways: to `loki.write`, to `loki.process` (`stage.json` then `stage.labels`) feeding `otelcol.receiver.loki`, and to a raw control receiver. Only the processed path got a top-level `trace_id` column. Non-JSON lines and lines with no or nested `trace_id` got none. Bodies were unchanged. The control showed that OpenObserve does not lift `trace_id` on its own, and the fake Loki got every line with no `trace_id` label. The empty-string case is described and the plan accepts it.
- R1, spike:openobserve-log-trace-links/2. I read stdout. The served `useViewTraceAction` rule needs `service_streams_enabled === false` and a value in the `trace_id_field_name` column, which defaults to `trace_id`. The button showed False with the default env and True with `O2_SERVICE_STREAMS_ENABLED=false`. The route's lookup in the `default` traces stream found both spans. The limit that nobody clicked through in a browser is stated, and the build's operator check covers it.
- Repo claims hold. `alloy.hcl` has `loki.source.file "nomad_alloc"` forwarding to `loki.write.default` (line 153) and runs Alloy v1.19.2. `openobserve.hcl` has an `env` block that does not set `O2_SERVICE_STREAMS_ENABLED`. `grafana.hcl` has the `derivedFields` trace_id matcher the plan copies. `cli/tests/test_alloy.py` and `cli/tests/test_openobserve.py` both exist. The OpenObserve leg it changes (`otelcol.receiver.loki` for the `nomad` stream) comes from the `openobserve-logs` plan, Intent 2, which this plan declares in `depends_on`.
- Side effects of turning off service streams: no other plan, doc or jobspec in the repo relies on service streams or their correlation tabs. A grep found matches only in this plan and in unrelated files.
- Facts: P1 is one cause, and O1 (behaviour) fixes it and can ship alone. O2 (docs, support) needs O1. O1's touches cover both jobspecs and both test files the prose names.

## Findings

None.

## Notes

The Grafana regex matches `"trace_id":"..."` anywhere in a body, nested keys included. `stage.json` with `trace_id = ""` reads only the top-level key (spike 1: nested under `ctx` gets no column). This is a small gap from Grafana's behaviour, not a break, since no service writes trace ids yet.
