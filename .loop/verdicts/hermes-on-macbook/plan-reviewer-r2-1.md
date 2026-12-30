---
type: verdict
title: 'Verdict: hermes-on-macbook plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-on-macbook: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T15:54:36+00:00'
slug: hermes-on-macbook
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

All four findings are resolved, and I found no new risk that breaks the plan. The notes hold three traps for the builder. The first can silently damage Hermes's history.

## Checked

- **Tunnel:** spike 5's script and output. radxa reached the Mac's loopback listener with 200, the LAN reached neither machine, and the key got no shell and no other listener. I agree that spike 4's tunnel lines are void.
- **radxa now (read only):** Hermes holds 127.0.0.1:9900 and 8644, so the tunnel cannot take them before the switch. `sshd -T` shows `allowtcpforwarding yes` and `clientaliveinterval 0`.
- **Proxy on loopback:** the last output line of spikes 4 and 5, a container calling 192.168.5.2:1934, is 200.
- **Facts:** `needs` and `touches` in `facts.json` against the revised prose.
- **First copy:** it leaves out only the uv and pip caches, which can be downloaded again.

## Findings

- **p1, resolved.** ADR 0075's loopback rule holds, the traffic is encrypted, and agentgateway's config stays as it is.
- **p2, resolved.** The timezone is explicit and the check would notice a shift.
- **p3, resolved.** Neither proxy can be reached from the LAN.
- **p4, resolved.** The order now matches what each outcome's checks need.

## Notes

For the builder, not findings:

- **The second copy must also delete.** The first copy runs while `state.db` is in use, so it can bring along a `state.db-wal`. A clean stop on radxa removes that file there. If the second copy only adds and overwrites, the old one stays on the Mac, and SQLite can replay its old pages over the newer database. Use a copy that deletes what the source no longer has, or remove every `-wal` and `-shm` file on the Mac first. Then run `PRAGMA integrity_check` before the start.
- **The tunnel can stay down after an unclean stop.** radxa's sshd sends no keepalives, so after a power cut or lost network it can hold both ports until TCP gives up, about two hours by default. The new tunnel is refused until then. Set `ClientAliveInterval` on radxa for this, and test a cut connection as well as a clean reboot. Spike 5 says reconnecting was not shown.
- **A failing tunnel must not stop Hermes.** In the same task group, a task that uses up its restarts fails the whole allocation. Give the tunnel its own job or group, or `restart { mode = "delay" }`. If it goes in `hermes.hcl`, O3's `touches` should name that file.
