---
type: verdict
title: 'Verdict: alloy-durable-positions reviewer round 1'
description: 'reviewer verdict for round 1 of alloy-durable-positions: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-10T07:55:51+00:00'
slug: alloy-durable-positions
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. There is one `nomad_dynamic_host_volume.alloy_data` with `for_each` over the five hostnames, using `mkdir`, `single-node-writer` and `file-system`, in the shape of `grafana_data`. The Alloy group claims it, the task mounts it at `/var/lib/alloy`, `--storage.path` points there, and `nomad_job.alloy` has `depends_on` on the volumes. The new tests check each eval row's `fails_when`, and the gates are green on my own stamp. Two knowledge pages are now slightly wrong (f1, f2). Both are plain wording fixes, so the label is fix.

## Checked

- Gates: `gate_stamp alloy-durable-positions` came back green (fingerprint a37fb99d...). pre_commit passed, cli_tests passed, r1 ran 4 tests, r2 ran 3, and r3 passed (1442 tests, kmctl check, grep).
- Correctness: I compared the new volume block with `grafana_data` and found the same fields, except that `value = each.value` replaces the literal hostname. A `depends_on` on a for_each resource is valid. I checked the five hostnames against `.okf/nodes/` and the placement table: firebat, orangepi4a, jetson-orin-nano, ubuntu and radxa-dragon-q6a, and no others are in the inventory. The jobspec volume claim matches the grafana.hcl field names. No `user` is needed, because spike 2 showed the image runs as uid 0. File positions are keyed by host-side paths under `/nomad/alloc/...`, and those stay the same across allocations, so keeping the positions on the volume does resume reading.
- r1 (`-k alloy_data`, 4 tests): a missing, extra or duplicate hostname fails `test_alloy_data_volume_is_on_exactly_the_five_nodes`. A different plugin fails `..._uses_mkdir`. Any capability that is not single-node-writer/file-system fails `..._offers_single_node_writer`, which checks every capability block and needs at least one. The constraint must use `each.key`/`each.value` on `attr.unique.hostname`.
- r2 (`-k storage`, 3 tests): the claim's type, source and both modes are each asserted. The mount volume must be alloy_data. The test requires exactly one `--storage.path` flag, under the mount destination and not under `/alloc`. Both source labels are pinned by exact list equality. I found no test that passes against broken code.
- The relaxed regex in `test_kv_secret_path_is_passed_into_alloys_templatefile` still requires one literal map whose only key is the KV path. It no longer needs the map to sit at the end of the block, which the new `depends_on` line forces.
- Consistency: observability-pipeline.md, placement.md and host-volumes.md now match the code. A grep for stale claims found f1. Reading host-volumes.md found f2. The comment changes follow minimal-comments: they give the reason for the volume and the silent-skip trap. No new .tf file was added.

## Findings

- f1: `.okf/architecture/deployment-layers.md:95` still says "all sixteen host volumes". The count is now seventeen, and host-volumes.md was updated while this page was not. It is not blocking, because the fix is a one-word edit.
- f2: host-volumes.md's front-matter description and its "Volume and job name the same node, twice ... Nothing checks the pair" invariant are no longer true for every volume. alloy_data's consumer is a system job that names no hostname, and `cli/tests/test_alloy.py` does check its node list. Adding a clause about the alloy exception fixes it. It is not blocking.

## Notes

r4 (after the apply) was not run, as instructed. The new prose line in host-volumes.md's "Volumes belong to root" bullet runs past 80 columns, the same as the lines around it that were already there. No gate enforces line width there.
