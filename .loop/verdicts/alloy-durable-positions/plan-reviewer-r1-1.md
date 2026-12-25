---
type: verdict
title: 'Verdict: alloy-durable-positions plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of alloy-durable-positions: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-09T20:41:02+00:00'
slug: alloy-durable-positions
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The plan holds. Spike 1 settles R1: volumes with the same name on different nodes work, a system job claims each node's own volume, and the plan picks up the access-mode catch. Spike 2 settles R2 for the uid and the 0700 directory. The open SELinux and podman part of R2 is covered because every one of the five nodes already runs a podman job that mounts a `mkdir` volume. R3 is the operator's acceptance, which is still pending. I found no unlisted risk that would break the approach.

## Checked

- Spike 1 README, stdout and run.json. On Nomad 2.0.4, two `alloy_data` volumes were both ready. Each was claimed only by the alloc on its own node. FailedTGAllocs was null and the node without a volume was skipped. The probe of a volume offering only `single-node-single-writer` got 0 allocs with `missing compatible host volumes`. The plan sets `single-node-writer` and adds a hostname drift test, so both catches are handled.
- Spike 2 README and stdout. `grafana/alloy:v1.19.2` runs as uid 0 and wrote `positions.yml` into a root:root 0700 directory. Offsets survived a stop and start (155, then 245), and only the 3 new lines were re-sent. The lag in the timed save matches the gap the plan accepts by design.
- R2 limit (podman and SELinux not tested). `.okf/nodes/placement.md` and the jobspecs show a podman `volume_mount` of a `mkdir` volume already in production on every node: postgres on firebat, seaweedfs on orangepi4a, embark on jetson-orin-nano, grafana, loki and prometheus on ubuntu, hermes on radxa-dragon-q6a. So this is not limited to ubuntu, as the plan's Grafana and Loki citation might suggest.
- Grafana and Loki set `user = "root"` explicitly, while the plan relies on Alloy's default user. Spike 2 shows that default is uid 0, so this holds.
- `services.tf`: the existing `nomad_dynamic_host_volume` blocks have the shape the plan copies. `nomad_job.prometheus` has the `depends_on` pattern. `nomad_job.alloy` currently has neither.
- `alloy.hcl`: `--storage.path=/alloc/data/alloy`, journald `max_age = "12h"`, and the alloc-log glob all match the plan's description of the cause.
- 2.0 facts. P1 is one cause. O1 (the volume, support) cannot ship value alone. O2 (behaviour) needs O1. Its touches cover alloy.hcl, the test and the two `.okf` pages the prose names. The facts match the prose.
- Scope is one change that spans one volume resource and one jobspec. No split is needed.

## Findings

None.

## Notes

- Build-time detail, not a finding: a "no-op jobspec change" that only edits a comment does not change the job struct, so Nomad makes no new allocation. That would make the post-apply check pass without testing anything. Use `nomad job restart -reschedule alloy`, or a real field change, so the new allocation actually starts on the volume.
- Spike 2 exercised only `loki.source.file`. The journald cursor goes through the same storage path, and the O2 restart check covers it.
- The alloy.hcl port comment still names rpi5, which is not in the five-node inventory. It is pre-existing and left alone here.
