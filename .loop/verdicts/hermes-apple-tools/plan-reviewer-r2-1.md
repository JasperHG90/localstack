---
type: verdict
title: 'Verdict: hermes-apple-tools plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of hermes-apple-tools: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-30T19:00:25+00:00'
slug: hermes-apple-tools
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revision fixes all four findings, and I found no new risk that would break the plan. The guard moves the Telegram-only limit from tool lists to the call itself, and Hermes's source supports that design.

## Checked

By reading only; nothing was run, and nothing on the Mac was touched. The Hermes source is the copy in the job's scratchpad. I did not check that its commit is the deployed one.

- **The hook runs before dispatch.** `agent/tool_executor.py` calls the `pre_tool_call` hooks in `_pre_tool_block`, and `model_tools.py` calls them for a tool unwrapped from `tool_call`.
- **It fails closed.** In `hermes_cli/plugins_dispatch.py`, a `pre_tool_call` callback that raises or times out adds a block directive. The callback runs in a copied context, so it sees the session variables.
- **Where the platform comes from.** The gateway binds `source.platform.value`. Cron binds an empty platform and sets `HERMES_CRON_SESSION` to 1, and it does not copy the job's Telegram origin. The API server binds `api_server`. The dashboard binds no platform.
- **The name matches.** MCP tools are registered as `mcp__<server>__<tool>`, which is the prefix the draft guard uses.
- **The draft `main.swift`.** `serve` ignores further arguments and starts the bundled `server.py` with an interpreter named in the bundle's `Info.plist`. It also sets `HOME` to the user's own folder, which settles a note from round 1.
- **Facts against prose.** O1 names Spotify and the Telegram limit, and its touches now include the guard, `hermes.hcl` and `services.tf`. O2 is unchanged and still matches.
- **Spikes.** R1 to R3 are settled as in round 1.

## Findings

- **p1**: resolved. A job that names `mac`, or gets it by naming no server, is refused when it calls a tool.
- **p2**: resolved. The dashboard and the API are refused, and the acceptance sentence now says that a call from anywhere else is refused.
- **p3**: resolved. The app no longer runs a program it is handed. The plan says that a native program of the same user can still borrow the permissions, and that ADR 0081 will state it.
- **p4**: resolved. O1 and the description name Spotify control.

## Notes

Not findings; for the build.

- Failing closed covers a hook that runs and fails. If the plugin does not load (a bad import, or its name missing from `plugins.enabled`), no hook is registered and cron, the dashboard and the API can call the tools. Test that `config.yaml` enables it, and include one refused call from outside Telegram in the live check.
- `_pre_tool_block` itself lets a call through if the dispatch code around the hooks raises. That is Hermes's own code, not the plugin's.
- Saving a Mail draft by AppleScript is still untried.
