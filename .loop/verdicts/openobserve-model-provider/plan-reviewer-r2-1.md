---
type: verdict
title: 'Verdict: openobserve-model-provider plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of openobserve-model-provider: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:22:49+00:00'
slug: openobserve-model-provider
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revision closes p1. OpenFGA takes a preshared key, OpenObserve sends it, and spike 3 shows both work at the production digests. R3 and R4 hold. One fact still says something other than the prose: O1 turns on `ZO_SSRF_ALLOW_LOOPBACK` but does not need O3, so a split could ship the loopback setting before OpenFGA is keyed. Fail, for a one-line fix.

## Checked

- Spike 3: README, stdout and the file list. Keyless calls to OpenFGA got 401 and OpenObserve panicked without a token. With `O2_OPENFGA_AUTH_METHOD=api_token` and the key, OpenObserve started and `/api/default/providers` answered 200. `/stores` answers 401 without the key and 200 with it, and `/healthz` stays open for the Consul check. That settles R3.
- Spike 4: the `ss` inventory. The 127.0.0.1 listeners left are OpenFGA (keyed), its metrics, Alloy's OTLP receivers on 4319 and 4320, and resolved.
- The listeners bound to all addresses each need their own login or only serve reads. Nomad and Consul use ACLs with default deny. ov-dash runs its own Vault OIDC login (ov-dash.hcl `AUTH_MODE = "vault-oidc"`), oauth2-proxy needs a login, and OpenObserve has its own login. node_exporter and Alloy's UI only serve reads. R4's conclusion holds.
- Nothing in the repo calls OpenFGA except OpenObserve (cli/tests only), so keying it breaks no other caller.
- Eval r5 now checks the live 401 and r6 checks both jobspecs and the shared `random_password`.
- 2.0 facts: P3, G2 and O3 match the prose, and O2 needs O1 and O3. O1's `needs` is the exception, see p2.

## Findings

- p1: resolved by O3, spike 3 and R3.
- p2: O1 carries the loopback setting with `needs: none`, while the prose and G2 make keying OpenFGA a precondition. plan.split reads `needs`, so it could ship O1 by itself or ahead of O3 and reopen p1. Make O1 need O3, or move the setting into an outcome that does.

## Notes

Spike 4 says listeners bound to all addresses "are reachable from any LAN host already". That is not true on orangepi4a. ufw denies incoming traffic by default (bootstrap/roles/firewall/tasks/main.yml), and 4182 and 4183 admit only 192.168.2.30 (services.tf:51, infrastructure/services.tf:537). Loopback does skip ufw. The conclusion still holds, because every such listener has its own login or only serves reads. Do not copy that sentence into the decision record. Spike 3 also notes a window of up to a minute between the two restarts when OpenObserve's role checks fail. That is a cutover note, not a risk to the plan.
