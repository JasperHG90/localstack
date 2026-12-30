---
type: verdict
title: 'Verdict: macbook-node plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of macbook-node: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T12:59:36+00:00'
slug: macbook-node
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach looks workable and nothing here invalidates it. R1 and R2 are settled well enough to build on. R3 is not: the recorded evidence does not show gVisor, and it does not support the port 1934 claim. One risk that follows from putting both jobs on one node is missing from the plan. The facts need two corrections before plan.split reads them.

## Checked

- Read the plan, its facts, the three later stubs, ADR 0066, the spike's outcome, output, job file and script, and the draft role with its logs. Nothing was run on the Mac or the cluster.
- R1: the spike output shows Calendar and Reminders granted through the self-responsible helper, and Mail and Notes answering `osascript`. The claim that the grant held after a reboot is in the outcome text only.
- R2: the output shows a `raw_exec` job with a Vault login named `jwt-nomad-macbook-spike` and a rendered template.
- R3: the output shows a container that starts, has no `/Users`, and cannot reach Vault on the LAN. The draft role asserts that Docker's default runtime is `runsc`, and that assertion passed. That is configuration, not a look from inside a container.
- Reboot: the 70 seconds are measured to Nomad's node registration. That Docker answered is in the outcome text only.
- P3 and O3: `eligible_nodes` in `cli/src/localstack_cli/api/health.py` counts every usable node, and neither `Job` nor `Node` in `nomad.py` holds a pool. The problem is real and the touches fit.
- The infrastructure jobs name the `default` pool or leave it out, and I found no job in the `all` pool. So existing jobs stay off the Mac.

## Findings

- **p1**: The spike's `gvisor` task runs `dmesg | head -2` first, and its log starts at the later `ls` line. gVisor normally answers `dmesg` with its own boot text. Empty output can mean a different runtime, or a `dmesg` that is missing or fails in that image, and the spike does not tell which. The draft's separate run (`b.txt` in the draft folder) has an empty kernel line too. That run also shows `blocked 192.168.5.2:1934`, while the plan states as a fact from the spike that a container reaches the Mac on port 1934. Its test cannot tell a dropped packet from a port with no listener, so the claim is untested, not disproved. The next step is a second spike with this question: does a container that Nomad starts on the Mac report gVisor's kernel, and does it reach a listener on the Mac's loopback port 1934 while the Mac's other listening ports, Vault, Nomad and OpenViking stay blocked? Record the whole port check in the spike's own output, and Docker's reported runtime for that container.
- **p2**: `sandbox.yaml.j2` mounts `/opt/nomad/data/alloc` with `writable: true`, because the docker driver binds a job's folders by that path. A Nomad client has one alloc folder for all its jobs. On macOS a task's `secrets/` is, from my knowledge of Nomad and not measured here, a plain folder in it. The plan forbids the home folder in the VM so that the sandbox is not one bug away from the Apple data. With this mount, one gVisor bug gives VM root the native job's tokens, and write access to any script or config that job runs from its task folder. ADR 0066 keeps the credentials out of the runtime for the same reason. A container alone does not see the other job's folder, so this needs an escape first, as on radxa today. The plan should list it as a risk and either settle it (for example by measuring what the VM can see of a native job, and by a rule that Hermes runs nothing from its task folder) or have the operator accept it. The decision record should say which.
- **p3**: plan.split decides on kinds and touches. O3 is a CLI fix with its own problem and goal that ships without the Mac role, so `support` is wrong. Whether the ticket then splits is for plan.split. The decision record needs a `new:.okf/decisions/` entry under O1 or O2.

## Notes

- Not a finding: the `deploy` policy's `submit-job` covers the whole default namespace, and no pool rule in the repo limits it. Naming the pool guards against accidents, not against a holder of that token. The decision record on who can start a job there should say so plainly.
- Not a finding: O1's test needs the self-responsible helper, which is now only in the spike. The build should say where its test copy comes from.
