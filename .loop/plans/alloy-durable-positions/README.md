---
type: plan
title: 'Plan: alloy-durable-positions'
description: Keep Alloy's read positions on a per-node host volume so a restart or re-registration re-ships no old logs.
slug: alloy-durable-positions
depends_on: []
status: draft
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T08:26:25+00:00'
---

# alloy-durable-positions

Relayed from: openobserve-alloy-traces, apply on 2026-12-09

## Intent

Alloy keeps its file and journal read positions under its storage path,
`--storage.path=/alloc/data/alloy` in
`deployments/infrastructure/services/alloy.hcl`. That directory belongs to one
allocation, so a re-registration that replaces the allocation starts Alloy
with no positions on all five nodes. It then re-ships every Nomad alloc log
file from the top and 12 hours of journald (`max_age = "12h"`). Applying
`openobserve-alloy-traces` did this twice on 2026-12-09, and Loki on ubuntu
(512 MB) was OOM-killed three times between 09:15 and 09:19 before it
recovered on its own.

`openobserve-logs` depends on this ticket. Its fan-out to OpenObserve cannot
take that replay: a 12-hour burst from five senders brought OpenObserve within
about 100 MiB of its 1024 MB limit, and OpenObserve dropped, inside an HTTP
200, every line older than 5 hours. `tail_from_end` was rejected as the fix
because it loses the first lines of every new alloc file.

The change moves the storage path onto a volume that outlives the allocation,
one per node:

1. `deployments/infrastructure/services.tf` gains one
   `nomad_dynamic_host_volume` named `alloy_data` on each of the five nodes
   (`firebat`, `orangepi4a`, `jetson-orin-nano`, `ubuntu`,
   `radxa-dragon-q6a`), written as one resource with `for_each` over the five
   hostnames, the `mkdir` plugin, a hostname constraint and a `capability`
   with `access_mode = "single-node-writer"`, the same shape as `loki_data`
   and `grafana_data`. A volume that offers only
   `single-node-single-writer` matches no claim and Alloy places nowhere
   (spike:alloy-durable-positions/1). The `mkdir` plugin creates the
   directory `root:root` with mode 0700. The block sits with the other host volumes, so no file is
   added (`.claude/rules/terraform-file-layout.md`). `nomad_job.alloy` gains
   `depends_on` on the volumes, as `nomad_job.prometheus` does.
2. `alloy.hcl` claims it with a group `volume "alloy_data"` (`type = "host"`,
   `source = "alloy_data"`, `access_mode = "single-node-writer"`,
   `attachment_mode = "file-system"`, as `grafana.hcl` names them), mounts it with a task `volume_mount` at
   `/var/lib/alloy`, and sets `--storage.path=/var/lib/alloy`. The Alloy
   v1.19.2 image runs as uid 0 and writes into the 0700 directory, so the job
   needs no `user` or `uid`/`gid` parameters
   (spike:alloy-durable-positions/2). The same `mkdir` volume mounted by the
   same podman driver already runs in production for Grafana
   (`deployments/infrastructure/services/grafana.hcl`) and Loki
   (`deployments/applications/services/loki.hcl`). The comment
   above the flag is updated to say why the path is a host volume.
3. `cli/tests/test_alloy.py` gains drift tests: the storage path sits under
   the `volume_mount` destination and not under `/alloc`, the group claims a
   host volume named `alloy_data`, and `services.tf` creates `alloy_data` on
   exactly the five hostnames with `single-node-writer`. A system job skips a
   node that lacks the volume with no error (spike:alloy-durable-positions/1),
   so the hostname check guards against a node silently going dark.
4. `.okf/components/observability-pipeline.md` ("positions in the alloc dir")
   and the host volume column of `.okf/nodes/placement.md` are updated to
   match.

The first apply of this change is the last replay, and the plan accepts it
rather than copying positions across. The new volume starts empty, so each
node re-ships its alloc files and up to 12 hours of journald once, the same
replay every Alloy re-registration causes today. Loki took about 4.6M lines a
day (53 lines/s) on 2026-12-09, so 12 hours of all sources is at most about
2.3M lines across the five nodes. This apply goes out before `openobserve-logs`
adds the OpenObserve leg, so that replay reaches only Loki, which has absorbed
it on every Alloy apply so far, at the cost of the OOM restarts above. Copying
the newest `/nomad/alloc/*/alloc/data/alloy` into the volume from a prestart
task would avoid it, but it adds a task and a script for a one-off event.

One gap stays by design. Alloy saves positions on a timer and again on a
clean shutdown, so a graceful stop replays nothing, but a SIGKILL or an OOM
kill replays the lines read since the last timed save
(spike:alloy-durable-positions/2). That is seconds of logs, not hours.

The outcome that shows it worked: after the apply, a second re-registration
of Alloy (a no-op jobspec change, or `nomad job restart -reschedule alloy`)
ships no log line older than the moment it stopped, on every node. Loki's
ingest rate shows no burst and its memory stays below 512 MB, and the
positions files under `data-alloy` in the `alloy_data` volume on each node
carry offsets from before the restart.

## Problems

- P1: Alloy stores its read positions in the allocation's own directory, so every re-registration on every node re-ships all alloc logs and 12 hours of journald

## Goals

- G1: Re-registering or restarting Alloy re-ships no log line it already sent, on all five nodes

## Outcomes

### O1: Each of the five nodes has an `alloy_data` dynamic host volume
- kind: support
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services.tf`, `cli/tests/test_alloy.py`
- checked by: a test that `services.tf` creates `alloy_data` on exactly the five hostnames, and `nomad volume status` listing five `alloy_data` volumes after the apply
- seen by: nobody

### O2: Alloy keeps its positions on that volume across restarts and re-registrations
- kind: behaviour
- goal: G1
- fixes: P1
- needs: O1
- touches: `deployments/infrastructure/services/alloy.hcl`, `cli/tests/test_alloy.py`, `.okf/components/observability-pipeline.md`, `.okf/nodes/placement.md`
- checked by: a test that `--storage.path` sits under the `alloy_data` mount and not under `/alloc`, and a second re-registration after the apply watched in Loki's ingest rate and memory
- seen by: operator

## Could invalidate this plan

- R1: Nomad may refuse five dynamic host volumes that share the name `alloy_data` on different nodes, or a system job may fail to claim a per-node volume by name. Settled by spike:alloy-durable-positions/1: on Nomad 2.0.4 same-name volumes on different nodes coexist, the system job's `volume` block claims each node's own volume, and a node without one is skipped silently. The volume must offer `single-node-writer` (a volume offering only `single-node-single-writer` gave 0 allocations), so the plan sets that capability and the hostname test guards the silent skip.
- R2: Alloy may not be able to write to the volume, because the `mkdir` plugin creates the directory `root:root` with mode 0700. Settled by spike:alloy-durable-positions/2: the Alloy v1.19.2 image runs as uid 0, writes its positions into a root:root 0700 directory, and keeps them across a stop and start. The podman mount and its SELinux relabel are already proven by the `mkdir` volumes Grafana (`deployments/infrastructure/services/grafana.hcl`) and Loki (`deployments/applications/services/loki.hcl`) mount under the same driver.
- R3: The first apply replays alloc files and up to 12 hours of journald from all five nodes into Loki at once, as every Alloy apply does today, and Loki may OOM-restart again as it did three times on 2026-12-09. The operator chose on 2026-12-09 to take this one replay rather than copy positions in; it stays open here until they record that with `loopctl plan accept`. spike:alloy-durable-positions/3 measured the cost of yesterday's replays: Loki lost the same 2 of 181 minutes from five of the six steady host streams, so one more replay can lose about 2 minutes of logs in Loki. It becomes a real loss only if `openobserve-logs` ships before this ticket, because then the replay also hits OpenObserve, which drops lines older than 5 hours; `depends_on` in that plan prevents it.
