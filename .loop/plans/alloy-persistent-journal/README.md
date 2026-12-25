---
type: plan
title: 'Plan: alloy-persistent-journal'
description: Ship journald from firebat, radxa-dragon-q6a and ubuntu, whose journal is persistent under /var/log/journal, which Alloy does not read.
slug: alloy-persistent-journal
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T18:26:29+00:00'
---

# alloy-persistent-journal

Relayed from: loki-removal, 2026-12-11. Found during its live check.

## Intent

Alloy's `loki.source.journal "journal"` in
`deployments/infrastructure/services/alloy.hcl` reads only
`path = "/run/log/journal"`. Read-only ssh checks on 2026-12-11 (19:10 UTC)
found two journal layouts:

| node | `/var/log/journal` | `/run/log/journal` | lines in the last hour |
|---|---|---|---|
| firebat | 4.1G, persistent | empty | 25,891 |
| radxa-dragon-q6a | 4.1G, persistent | empty | 92,436 |
| ubuntu | 4.1G, persistent | empty | 38,836 |
| jetson-orin-nano | absent | 142M | 27,072 |
| orangepi4a | empty dir, `Storage=volatile` | 20M | 16,748 |

Alloy's `loki_source_journal_target_lines_total` reads 0 on the three
persistent nodes, so OpenObserve's `journal` stream has never held their lines.

Fix: drop the `path` attribute. With no path, Alloy v1.19.2 calls
`sd_journal_open` with `SD_JOURNAL_LOCAL_ONLY`, which reads both
`/run/log/journal` and `/var/log/journal` for the node's machine id. The job
already mounts `/var/log` read-only, `/run/log/journal` and `/etc/machine-id`,
so no mount changes. One config then serves both layouts, and no node holds
files in both directories outside the seconds between boot and journald's
flush.

The replay on first start stays bounded. Alloy keys the cursor by component
name (`journal`), not by path, so jetson-orin-nano and orangepi4a resume from
their cursor. Alloy's `seekToStart` starts at now minus `max_age` (`1h`) when
there is no cursor, or the cursor is older, so each persistent node ships at
most its last hour: about 92,000 lines on radxa-dragon-q6a, once.

In steady state the three nodes add about 44 lines/s to the `journal` stream,
which the existing batch and queue settings carry (5 s batches stay far under
2,000 lines). Nearly all of it is `podman.service` logging each stats poll the
Nomad driver makes; filtering that is a separate choice, out of scope here.

Memory: the operator decided on 2026-12-12 to raise Alloy's memory limit on
every node from 108 to 192 MB, with `GOMEMLIMIT` from 92MiB to 163MiB, about
85% of the limit as before. `max_age` stays `1h`. With OpenObserve up, the
replay of radxa-dragon-q6a's last hour peaks at 63 MiB anon for the journal
leg, and live Alloy uses about 84 MiB in all, so 192 MB holds it with room; the
old 108 MB would not. With OpenObserve down at first start, the journal leg
alone peaks at 156 MiB, so the apply checks OpenObserve is up first. The raise
costs 84 MB of Nomad memory per node, and every node had at least 328 MB free
on 2026-12-12 after the operator cut ov-dash and OpenFGA (commit 40b8f7162). A
Nomad dry-run plan of the job at 192 MB placed on all five nodes.

## Problems

- P1: journald lines from three of five nodes never reach OpenObserve

## Goals

- G1: every node's journald reaches OpenObserve

## Outcomes

### O1: OpenObserve's journal stream gets lines from all five nodes
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/alloy.hcl`, `cli/tests/test_alloy.py`, `.okf/components/observability-pipeline.md`
- checked by: a count of journal lines per host in OpenObserve after the apply, with no duplicates and no line older than the hour before the apply
- seen by: operator

## Could invalidate this plan

- R1: Replaying the persistent journal's last hour raises Alloy's memory past its new 192 MB limit on a node, or floods OpenObserve. Holds with OpenObserve up (63 MiB peak for the journal leg, spike:alloy-persistent-journal/2); with OpenObserve down the journal leg alone reaches 156 MiB (spike:alloy-persistent-journal/1), so the apply checks OpenObserve is up first and reads every node's Alloy memory and OOM counter after.
