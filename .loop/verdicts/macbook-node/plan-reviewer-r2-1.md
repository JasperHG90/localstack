---
type: verdict
title: 'Verdict: macbook-node plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of macbook-node: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T13:05:04+00:00'
slug: macbook-node
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

All three findings are resolved, and I see no open risk that could break this plan. Two untested points about published ports and data volumes belong to `hermes-on-macbook`. They are in the notes.

## Checked

- Read the revised plan, spikes 2, 3 and 4 with their scripts and output, the revised VM template, the Nomad template, the current `hermes-runtime` job and the `hermes-on-macbook` stub. Nothing was run on the Mac or the cluster.
- Spike 3's `blocked Mac 1934`: spike 2 started at 13:01:27 with listeners that live 75 seconds, and spike 3 started at 13:02:40. Its listener check could therefore have met the old listeners just before they expired. That fits the explanation in its README, and spike 4 tests the port with fresh ones.
- Spike 4 starts its containers with `docker run` in the VM, not through Nomad. Both use the same Docker, default runtime and bridge, and spike 2 shows 1934 open from a Nomad container.
- Problems, Goals and Outcomes match the prose.

## Findings

- **p1**: resolved. The kernel line comes from inside a container that Nomad started, and the port check had real listeners on 1934, 1935 and the Mac's Nomad port.
- **p2**: resolved. `mounts: []` removes the path from the VM to the native job's tokens and files. Spike 3 measured it from inside the VM.
- **p3**: resolved. Both facts are corrected.

## Notes

- For `hermes-on-macbook`, untested: Hermes must open an SSH connection to the runtime, and no spike published a container port through Nomad. From my knowledge of Nomad, the docker driver asks Docker to bind the port on the node's own address. Here that is 192.168.2.32, which the VM does not have, so the bind may fail. A loopback host network in the Mac's `nomad.hcl` is a likely fix. It is worth adding to that ticket's risks, or trying while this role is being built.
- For the same ticket, also untested: whether the docker driver accepts a Docker volume for the runtime's data with the plugin's present settings.
- The egress rules are inside the VM, so root there could remove them. An escape from gVisor then reaches the LAN and the Mac's loopback ports, as an escape on radxa does today. R4 covers the tokens only, and the decision record should mention this.
- That Docker answered after a reboot is still only in spike 1's outcome text. The plan's own check, both test jobs again after a reboot, covers it and should run with the VM that has no mounts.
