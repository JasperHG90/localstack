---
type: verdict
title: 'Verdict: nomad-log-job-label plan-reviewer round 3'
description: 'plan-reviewer verdict for round 3 of nomad-log-job-label: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T10:36:20+00:00'
slug: nomad-log-job-label
pass: plan-reviewer
round: 3
body_schema: verdict/1
---

## Summary

The new source works. Spike 9 shows the workload identity with a read-job job_acl lists the node's allocs on both podman versions, and spike 11 shows discovery.file into loki.enrich labels matched lines and passes unmatched ones. Positions stay on the alloy_data host volume, so the destructive update (a new task in the group) replays nothing. The risks that remain are in how the sidecar sits next to Alloy. It shares Alloy's fate (p2). Alloy's 112 MB rests on a snapshot rather than a peak (p3). CPU is not funded the way memory is (p4). Copying the Grafana heredoc pattern breaks a Python file and no test would catch it (p5). Separately, O5 is mislabelled as support (p6). Each has a small, named fix, and none needs a rethink.

## Checked

- Spikes 9, 11 and 12: their READMEs, stdout, and the job, policy and script files. Spike 9's maxrss_kb is 16284 on jetson and 15876 on radxa, against a 16 MB limit. Spike 12's script reads RssAnon/RssFile once and memory.events oom_kill. It does not read memory.peak or VmHWM. It prints only the memory column of each node's reservation.
- alloy.hcl: one group `alloy` with task `alloy` on podman. Positions are on the alloy_data host volume (`--storage.path=/var/lib/alloy`), so the new alloc keeps them. Resources are cpu 200, memory 128, memory_max 256. There is no restart block. The file glob does not match `alloc/nomad_allocs.json`.
- grafana.hcl: the dashboard templates put `${...}` indented inside `<<-EOF`, which is harmless for JSON and breaks Python.
- machine_roles.tf: nomad_acl_policy `deploy` and `dash_read` use `provider = nomad.manage`, so the new policy fits there.
- Ansible templates: both nomad_client and nomad_server have a `plugin "nomad-driver-podman"` block, so O5's touches are right.
- The 2.0 facts: O1 → O2 → O3 → O4 needs are right. Fixes and touches match the prose. O5 is wrong (p6).

## Findings

- p1: resolved. The poller design does not depend on when a container was created.
- p2: the sidecar shares Alloy's fate and has no margin on memory. Use a poststart sidecar with restart mode delay and a limit above the measured peak.
- p3: the 84 MB peak is a snapshot. Measure memory.peak, or set GOMEMLIMIT.
- p4: CPU is not funded. Take the sidecar's CPU out of Alloy's 200.
- p5: the Grafana-style heredoc indents only the first line of the Python script. Put the interpolation at column 0 and test that the rendered script is byte-identical.
- p6: O5 can ship alone. Mark it as a behaviour or split it out.

## Notes

The databases-metrics change already on main in alloy.hcl (commit 5bd2649b0) must be carried, as the plan says. Rebasing at build time handles that. The sidecar is a new privileged reader of the Nomad API, so it may meet the decision-record bar at build time.
