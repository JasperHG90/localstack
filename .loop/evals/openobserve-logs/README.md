---
type: eval
title: 'Eval: openobserve-logs'
description: 'Definition of done for openobserve-logs: 10 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T08:34:07+00:00'
slug: openobserve-logs
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 0ca035151965d5eeb9ba8634e94af5a59f84d8c40990c83a87c7f134ebfcc73f
  at: '2026-12-10T08:34:07+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: both sources (loki.source.file "nomad_alloc" and loki.source.journal "journal", labels unchanged) still forward to loki.write.default, which is byte for byte as before, and each also forwards to an otelcol.receiver.loki for its own OpenObserve stream
  Fails when: a source label changes, a source stops forwarding to loki.write.default, loki.write.default differs from before, or a source has no OpenObserve leg
- r2: O1: each OpenObserve stream runs receiver, then otelcol.processor.batch with timeout "5s" and send_batch_max_size 2000, then otelcol.exporter.otlphttp to the OpenObserve endpoint with a stream-name header of nomad or journal, retry_on_failure max_elapsed_time "15m" and sending_queue queue_size 1000
  Fails when: a stream has no batch processor, a batch setting or retry or queue value differs, an exporter has no stream-name header, or the two streams share a name
- r3: O1: the OpenObserve legs authenticate with the token read from secrets/openobserve_token, never a literal; the journal source keeps max_age "1h"; the file source sets no tail_from_end
  Fails when: a token literal appears in alloy.hcl, the auth reads anything else, max_age differs, or tail_from_end is set
- r4: O2: gates pass and the knowledge bundle checks clean
  Fails when: just pre_commit, the cli tests or kmctl check fails
- r5 (judgment): after the apply (alloy-durable-positions already applied), a test line logged by a Nomad task and one by logger on each of the five nodes is found in OpenObserve's nomad and journal streams by host, and no line in OpenObserve is older than an hour before the apply
  Fails when: any node's test line is missing from either stream, or OpenObserve holds lines from more than an hour before the apply
- r6 (judgment): after the apply, Alloy's memory per node is read from Nomad allocation stats and recorded in .okf/components/observability-pipeline.md, and no Alloy allocation shows an OOM kill
  Fails when: the numbers are not recorded, or any Alloy allocation was OOM-killed after the apply
- r7 (judgment): over the first full day after the apply, each OpenObserve stream's line count is within 1% of Loki's count for the same source
  Fails when: either stream differs from Loki by more than 1%
- r8: O3: the openobserve task's resources in deployments/applications/services/openobserve.hcl set memory = 1536, pinned by a test in cli/tests/test_openobserve.py
  Fails when: memory is any other value, or no test pins it
- r9 (judgment): O3: right before the apply, orangepi4a's nomad_client_unallocated_memory from live Prometheus is 512 MB or more and is recorded; after the apply the OpenObserve allocation runs with a 1536 MB limit
  Fails when: the reading is under 512 MB or not recorded, or the allocation is unplaced or runs with another limit
- r10 (judgment): O3: a day after the apply, a 24-hour search on OpenObserve's Logs page answers and the OpenObserve allocation shows no OOM kill or restart since the apply
  Fails when: the search fails, or an OOM kill or restart appears
