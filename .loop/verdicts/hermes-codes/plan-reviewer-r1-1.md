---
type: verdict
title: 'Verdict: hermes-codes plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-codes: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T18:28:26+00:00'
slug: hermes-codes
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, and the spike settles R1. One rollout step is missing: nothing in the plan opens port 1936 in the VM that is running, so O2 fails after merge and apply. Two facts also differ from the prose. All three are small revisions, and the ticket does not have to be rethought.

## Checked

- Spike hermes-codes/1: README, stdout, stderr, run.json, the script and the proxy copy. The evidence answers R1. The spike itself says that port 1936 is still closed and that the way from the sandbox was not tested.
- The live VM, read only. It has 12 CPUs, 20 GiB and 200 GiB, as the plan says. Its `sandbox_egress` fence and its `~/.lima/sandbox/lima.yaml` allow port 1934 only.
- The `macos_node` role: the VM is created once (`creates:`), and the provision script exits early when `runsc` and `dockerd` exist.
- Hermes source in the session scratchpad (its pyproject has version 0.0.0, so I could not confirm it is 0.23.4): the 600 second cap and its variable exist, and so do the two tool deadlines and the five toolset names. `delegate_task` is exempt from the sequential deadline. With the ssh backend, vision reads host files only from the media caches. A path the model gives to `text_to_speech` must be under `HERMES_WRITE_SAFE_ROOT`.
- `hermes` may already call `gemini/` models through agentgateway.
- The CI workflows: none runs on a push to a `hermes/` branch by itself.
- ADR 0066: the proxy keeps the credential out of the sandbox. The plan's draft ADR 0080 has to cover the new address, because 0066 lets the runtime reach only the internet and the OpenViking proxy.
- `loopctl plan lint`: clean.

## Findings

- **p1**: `.okf/nodes/macbook.md` says that a changed `sandbox.yaml` does not reach the VM. The in-place `limactl edit` resize does not change the firewall either, and the early exit in the provision script means that a rerun would not. The documented route deletes the VM and the volume `hermes_runtime_data`, and this rollout runs without the operator. Add the step to the plan and to the node page: write the new rule to `/etc/nftables.d/sandbox-egress.nft` in the VM and load it with `nft -f`. Do not restart `sandbox-egress.service` for this, because `docker.service` has `Requires=` on it, so Docker would restart too. Then check a connection from the container to 192.168.5.2:1936.
- **p2**: the runtime already has git, and O2's changes are the proxy, the firewall rule and `start.sh`. Sharing the image tag with O1 is an overlap in files, not a dependency. Set `needs: none`, or say in the prose why a push has to wait for O1.
- **p3**: the Intent says the fact memory was full at 2,200 characters, and O3 promises that memory has room, but P3 lists only the missing Telegram tools. Add a problem for it, and an outcome that fixes it or a reason it belongs to O3. The Intent also ships a draft ADR 0080, so add its path to O2's `touches` with `new:`.

## Notes

- The draft ADR 0080 in the worktree is still the empty template.
- The worktree's diff against main also turns ADR 0079 back to `draft` and drops its `verified` entry. The branch probably predates the acceptance on main. Update it from main before landing.
