---
type: eval
title: 'Eval: openobserve-log-trace-links'
description: 'Definition of done for openobserve-log-trace-links: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T06:12:09+00:00'
slug: openobserve-log-trace-links
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 1c1d8ceb9ff5b02aa112abc2a90ce4a92ba05ea70ccb4042ad1ff5f4665172a1
  at: '2026-12-10T06:12:09+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: the OpenObserve job's env sets O2_SERVICE_STREAMS_ENABLED to "false"
  Fails when: the env key is missing or holds any other value
- r2: O1: loki.source.file "nomad_alloc" keeps its label and forwards to loki.write.default (byte for byte as before) and to a loki.process whose stage.json extracts trace_id and stage.labels sets it, which forwards to the nomad stream's otelcol.receiver.loki; the journal source gets no such stage
  Fails when: the source label changes, loki.write.default differs, the loki.process or either stage is missing, the processed path does not reach the nomad receiver, or loki.write receives the processed path
- r3: O2: gates pass; docs/reference/monitoring.md and .okf/components/observability-pipeline.md say a log line's trace link comes from its top-level trace_id
  Fails when: just pre_commit, the cli tests or kmctl check fails, or either page does not mention trace_id
- r4 (judgment): after the applies (openobserve-logs already live), a JSON line with a known 32-hex trace_id written by a test allocation is in the nomad stream with a trace_id column, and its log detail shows View Trace, which opens that trace
  Fails when: the column is missing or wrong, the button is absent, or it opens another trace or none
