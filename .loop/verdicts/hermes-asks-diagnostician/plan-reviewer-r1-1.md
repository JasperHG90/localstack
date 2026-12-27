---
type: verdict
title: 'Verdict: hermes-asks-diagnostician plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-asks-diagnostician: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-27T05:57:51+00:00'
slug: hermes-asks-diagnostician
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: the toolset, the config key and the sidecar route do what the plan says. Nothing invalidates it. Four things need a revision, and the first is a security choice for the operator: the toolset lets the model call any URL from Hermes's own process, not only the diagnostician.

## Checked

Read, not run: hermes-agent v0.23.4 source, the repo and the spike's script and output. Nothing on the cluster was touched.

- Listed risk. Spike 1 answers it. It ran Hermes's client code and the real sidecar image. Without the `a2a` policy the call left the sidecar with no token and got 401. With the policy on a route of its own, both card and call used 127.0.0.1:8093 with the token. It did not cover TLS, and it stubbed Hermes's config loader.
- Telegram toolset. `_get_platform_tools` keeps a plugin toolset named in an explicit list, so `a2a` on Telegram works. `a2a` is in `_DEFAULT_OFF_TOOLSETS`, so email, a2a and default cron runs do not get it by themselves.
- Peers. The client reads top-level `a2a_agents` through `load_config_readonly`, and the tools show up when that key is set.
- Gateway. `hermes` is already among the diagnostician's callers and not among the orchestrator's.
- Facts against prose. O2 as support for O1, `needs` and `fixes` match.

## Findings

**p1: the tool reaches more than the diagnostician.** `_resolve_peer` in `plugins/platforms/a2a/tools.py` accepts a full URL in place of a name, and `_http_json` calls `urllib` directly. Hermes's web extract tool checks `is_safe_url`, and this one does not. Hermes runs with host networking on radxa, so the model could send requests to loopback ports, LAN services and the internet. What limits it: a direct URL carries no token, the POST has a fixed JSON-RPC shape with free text only in the message, and only card fields, a JSON-RPC result or an error come back. ADR 0066's rule binds the runtime job, but its reason was that a web page with hidden instructions could reach every service on the LAN. Either restrict the tools to configured names, for example with a wrapper or a plugin hook, or list the risk and have the operator accept it. If a hook is chosen, a spike should answer: can a Hermes 0.23.4 `pre_tool_call` hook refuse an `a2a_call` or `a2a_discover` whose target is a URL?

**p2: cron is a way around the platform list.** `platform_toolsets.a2a` and `.email` both list `cronjob`. The tool forwards `enabled_toolsets`, `_normalize_enabled_toolsets` only checks that it is a list, and `_resolve_cron_enabled_toolsets` puts it ahead of the platform config. Only `agent.disabled_toolsets` overrides it, and that would switch Telegram off too. Drop `cronjob` from the platforms that must not reach agents, or stop claiming the separation and have the operator accept it. Row r1 would pass while the claim is false.

**p3: 420 seconds comes first.** `_DEFAULT_CONCURRENT_TOOL_TIMEOUT_S` is 420 and the sequential deadline falls back to it. `register_tools` passes neither `execution_timeout` nor `deadline_floor`. The diagnostician's `RunTimeout` is 8 minutes. A long diagnosis ends as a tool timeout in Hermes, although a test of the peer's `timeout` passes. Most answers come within two minutes, so this hits only slow ones.

**p4: missing touches.** `test_a_caller_gets_the_tools_of_a_telegram_chat` fails as soon as Telegram alone gets `a2a`. The variable's description becomes wrong for the same reason. Add both files to O1.
