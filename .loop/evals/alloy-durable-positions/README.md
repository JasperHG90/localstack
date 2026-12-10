---
type: eval
title: 'Eval: alloy-durable-positions'
description: 'Definition of done for alloy-durable-positions: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T07:42:31+00:00'
slug: alloy-durable-positions
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 1b18eb64a25091b1d33c74ffbfe73d13e81288403cd48d848a2af017d1fa4a7a
  at: '2026-12-10T07:42:31+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: deployments/infrastructure/services.tf creates nomad_dynamic_host_volume "alloy_data" with the mkdir plugin on exactly the five node hostnames (firebat, jetson-orin-nano, orangepi4a, radxa-dragon-q6a, ubuntu), each offering access_mode single-node-writer
  Fails when: a hostname is missing or extra, the plugin differs, or a volume does not offer single-node-writer
- r2: O2: the Alloy job claims volume alloy_data (type host, access_mode single-node-writer, attachment_mode file-system), mounts it, and runs with --storage.path under that mount, not under /alloc; the source labels loki.source.file "nomad_alloc" and loki.source.journal "journal" are unchanged
  Fails when: the claim, mount or modes differ, --storage.path is missing or under /alloc, or a source label changes
- r3: O2: gates pass and the knowledge pages name the alloy_data volume
  Fails when: just pre_commit, the cli tests or kmctl check fails, or observability-pipeline.md or placement.md omits alloy_data
- r4 (judgment): after the apply, nomad volume status lists five alloy_data volumes, Alloy runs on all five nodes, and a second re-registration (nomad job restart -reschedule alloy or a real field change, not a comment-only edit) shows no replay: Loki's ingest rate and memory stay near steady instead of spiking as on 2026-12-09
  Fails when: fewer than five volumes or Alloy allocations, or the second re-registration spikes Loki's ingest or OOM-restarts it
