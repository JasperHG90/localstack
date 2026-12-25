---
type: verdict
title: 'Verdict: openobserve-infra-views plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of openobserve-infra-views: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T20:38:12+00:00'
slug: openobserve-infra-views
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

Round 1's p1 is fixed. Spike 9 shows the collector stays at about 50 MiB under a hard 128 MiB cap with GOMEMLIMIT and memory_limiter, and the plan now sizes the job that way. One premise is still open. The plan checks node room with `nomad node status -verbose`, which the deploy token cannot read, and it leaves the room question to apply time even though the answer decides whether the outcome can happen at all.

## Checked

- Round 1 verdict, finding p1.
- Spike 9: README, run.json (exit 0, 639 s), stdout. Docker HostConfig shows Memory and MemorySwap of 134217728, OOMKilled false, RestartCount 0, the same pid for 601 s, VmHWM 55.4 MiB, six streams, the Hosts row with os_type linux, and 0 memory_limiter lines. This settles the startup-peak risk for 128 MiB. It ran under docker on amd64 only, and O2's day-later no-restart row covers podman and arm64.
- The plan's memory design: `memory = 128`, no `memory_max`, `GOMEMLIMIT=100MiB`, limiter 100/20 first in the pipeline. This matches spike 9's config, and O2's checked-by pins it.
- The node-read path: the `deploy` policy in `deployments/infrastructure/machine_roles.tf` grants namespace job and host-volume capabilities only, with no `node` block. Only `dash-read` has `node { policy = "read" }`, and the session cannot get that token. `nomad-alloc-logs-readable` records this token getting 403s. spike:mlflow-to-openobserve/2 got unallocated memory from Prometheus (`nomad_client_unallocated_memory`) instead, and Prometheus is still listed at ubuntu:9090 in observability-pipeline.md.
- Room context: radxa had 598 MB free by 2026-09 (radxa-dragon-q6a.md), and orangepi4a had about 680 MB left after OpenFGA (orangepi4a.md). These are old snapshots, so the current figure is unknown.
- The depends_on note from round 1 is now in item 3 and in O1's checked-by.
- 2.0 facts: P1/P2, G1/G2 and O1 (support, needs none, fixes P2) and O2 (behaviour, needs O1, fixes P1) still match the prose.

## Findings

- p1 (resolved): spike 9 and the revised memory design settle it, as described under Checked.
- p2 (premise, blocking): the planned source for the room check, `nomad node status -verbose`, will 403 with the deploy token. The check matters, because if radxa lacks 128 MB unreserved the system job skips it, Hosts shows four nodes, and the ticket stops after the build. The spike should answer this question: what is `nomad_client_unallocated_memory` on each of the five nodes now, from Prometheus at 192.168.2.47:9090, and is every node at least 128 MB? Cite that spike in R4 and use the same Prometheus query for the pre-apply recheck.

## Notes

- The eval still has 0 rows.
