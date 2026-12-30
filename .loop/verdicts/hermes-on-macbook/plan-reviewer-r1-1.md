---
type: verdict
title: 'Verdict: hermes-on-macbook plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-on-macbook: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T15:50:24+00:00'
slug: hermes-on-macbook
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds: native Hermes, the runtime in the VM, the two-pass copy and the switch all fit the code and the spikes. Four things need a revision. One breaks an accepted decision (p1), two would go wrong without any listed check noticing (p2, p3), and one is a wrong dependency in the facts (p4). None needs a rethink, and the ticket need not be split.

## Checked

- **R1:** spike 1's output shows the imports, the OpenViking provider, a transcription, the dashboard and the gateway on the Intel Mac. It does not show cron, A2A, a model call or real data. The plan checks most of those after the switch.
- **R2:** spike 2's output shows pf admitting radxa to one port and refusing this container. The spike says itself that the plain HTTP is not covered. See p1.
- **R3:** spike 3's output shows runsc, ssh, `browse`, the blocked addresses and the kept file. Its `runtime.sh` was not saved with the spike, so I read the output only.
- **Two gateways at once:** the job keeps its id `hermes`, and the plan stops it before the second copy and the start. I found no path in the plan that runs both.
- **Apply order:** `hermes_data` and `hermes_runtime_data` are in the infrastructure root, which the plan touches only for HAProxy, so the old volumes survive. In the applications root `nomad_job.hermes` already waits for agentgateway and the runtime.
- **Vault:** the roles bind on job id, and `hermes-github` also on the task name `github-token-refresher`. No role binds on a node. The names must stay.
- **Data on radxa (read only):** the Mac has 431 GB free. Outside `home/.cache`, 75 paths differ only in case. They are in `home/.local/share`, `tmp` and one stray skill file, so this breaks nothing.
- **Clocks:** `date` on both machines and in the Hermes container, `hermes_time.py` in the image, and `next_run_at` in `cron/jobs.json`.
- **Facts against the prose**, outcome by outcome.

## Findings

**p1. The webhook leaves loopback against ADR 0075.** The record is accepted and says Hermes "MUST listen for it on loopback only". Whatever enters there counts as the operator's own words, which is why the rule exists. The plan opens 8644 to the LAN behind pf and does not mention the record. Either add a record that replaces this requirement, for the operator to accept, and list it in `touches`, or keep the listener on loopback. The record should also accept that A2A tokens and the report's text cross the LAN unencrypted, since the spike left that open.

**p2. Cron times shift.** The container's clock is UTC and the Mac's is CET. Hermes reads `HERMES_TIMEZONE`, then `timezone` in its config, then local time. No timezone is set in the job or in `config.yaml`, and the active jobs' `next_run_at` values are stored at `+00:00`. The plan promises the same cron jobs. Say which timezone is meant and set it, and have the check compare the next run times before and after.

**p3. Port 1934 is open to the LAN.** `OV_LISTEN_HOST` is `0.0.0.0` in `hermes.hcl`, because the runtime's bridge needs it on radxa. The proxy adds Hermes's token to every call and asks the caller for nothing. The plan lists the ports pf guards and 1934 is not one of them, so the planned port probes would not catch it. According to the comment in `sandbox.yaml.j2`, the VM reaches the Mac's loopback listeners through 192.168.5.2, so binding to 127.0.0.1 should be enough. The Python replacement for `llm-token-proxy` must be loopback only too.

**p4. O1 and O3 depend on each other the wrong way.** O1 is checked by Telegram, email, cron, a voice note and a shell command. None of these uses HAProxy or agentgateway's routes to Hermes. O3 cannot be checked, and would cut the working routes, before O1 is live. Make O3 need O1, or fold the two into one outcome, because plan.split decides on these facts.

## Notes

For the builder, not findings:

- Both jobs register services with Consul, Nomad's default provider. The Mac has no Consul agent, so the jobs would not be placed until those blocks are dropped or use `provider = "nomad"`.
- The image's start-up also runs `skills_sync.py` and sets `HOME`, `HERMES_WEB_DIST` and `HERMES_TUI_DIR`. The native job has to do this itself.
- `deployments/applications/services/dash/tiles.json` names radxa as Hermes's node and gives `radxa-dragon-q6a:8642` as its address. `gitconfig` reads `/alloc/data/github-token`. Neither file is in `touches`.
