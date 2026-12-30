---
type: verdict
title: 'Verdict: hermes-apple-tools plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-apple-tools: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T18:50:48+00:00'
slug: hermes-apple-tools
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: signing, responsibility and reading the databases are settled by the spikes. The plan's main safety limit, that only Telegram gets the server, does not hold as written (p1, p2). The claim that only the app has Full Disk Access is wrong for the drafted program (p3). All four findings can be fixed by revising the plan.

## Checked

- R1 and R2: read spike hermes-apple-tools/1, its script and output. A second build meets the first one's requirement, and a child counts as the app. A real grant surviving an update was not tested, and the spike says so.
- R3: read spike hermes-apple-tools/2. Mail, Notes and Messages were read. WhatsApp was not, and the spike says so.
- Hermes: read `_merge_mcp_into_per_job_toolsets` and `_resolve_cron_enabled_toolsets` in `cron/scheduler.py`, `_merge_mcp_servers` in `hermes_cli/tools_config.py`, the `enabled_toolsets` parameter in `tools/cronjob_tools.py`, and the callers of `_get_platform_tools` in `tui_gateway/agent_factory.py` and `gateway/platforms/api_server.py`. This was the source copy in the job's scratchpad; I did not check that its commit is the deployed one.
- This repository: `config.yaml`, `hermes.hcl`, the role `macos_hermes`, `register-cron.sh`, `.okf/components/hermes.md`, and the hermes-codes branch.
- Read the draft `main.swift`, `server.py`, `build.sh` and `Info.plist`. Nothing was run on the Mac.
- Compared the problems, goals and outcomes with the prose.

## Findings

**p1.** A job's own list wins over `platform_toolsets.cron`. `["web"]` gets every enabled server, and `["mac", "web"]` gets `mac` by name. `config.yaml` already gives this reason for disabling `a2a` globally: "platform_toolsets cannot keep it off, because a cron job names its own toolsets". `email`, `a2a` and `telegram` all have `cronjob`. So text in a mail or another agent's task can lead to an unattended job that reads the operator's mail. The plan needs something that enforces the limit, for example a check in code on the job's list, together with a decision on `cronjob` for `email` and `a2a`. Otherwise it must state the limit as weaker and have the operator accept that. Jobs already stored on the Mac may also carry lists that name no server, so they need a look.

**p2.** The dashboard task runs the agent as platform `cli`, and the API server runs it as `api_server`. Give each an entry that names `github` only, or `no_mcp`, or say that the operator's own Desktop sessions should have `mac` and change the acceptance sentence. A test should cover every platform that Hermes resolves, not only the three named.

**p3.** Let `serve` take no command: fix the interpreter and the `server.py` inside the signed bundle. The Python environment and the signing key are also writable or readable by the same user, so native code can still get around it. The plan and ADR 0081 should say what the app does protect against (the model's sandboxed shell, and accidental access) instead of claiming Nomad and Hermes have no way to it.

**p4.** Name Spotify control in O1, or give it its own outcome.

## Notes

Not findings; building will settle them.

- The hermes job sets `HOME=/opt/data`, and `server.py` uses `Path.home()`, so the entry in `config.yaml` has to set `MAC_TOOLS_HOME`.
- Saving a Mail draft by AppleScript has not been tried in any spike.
