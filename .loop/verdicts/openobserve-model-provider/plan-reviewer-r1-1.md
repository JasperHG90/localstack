---
type: verdict
title: 'Verdict: openobserve-model-provider plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-model-provider: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:17:14+00:00'
slug: openobserve-model-provider
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The spikes settle R1 and R2: a LAN endpoint is refused, the loopback forwarder with `ZO_SSRF_ALLOW_LOOPBACK=true` works at the production digest, PUT updates in place, and providers take only a literal `api_key`. One unlisted risk could break the design. The loopback flag is global, and OpenFGA, which holds OpenObserve's role bindings, listens on the same host's loopback with no key. Fail until the plan deals with that.

## Checked

- Spike 1: README, stdout and judge_spike.sh. The LAN POST got a 400 even with `ZO_SSRF_ALLOWED_CIDRS`. The loopback provider registered, 3 of 3 judge runs scored once the template named the output keys, and the PUT kept the id and the saved key. The spike ran without OpenFGA and without `O2_AI_ENABLED`. That does not change what it shows for providers.
- Spike 2: auth is a literal `api_key` encrypted at rest, `SecretOwnerKind` has no provider variant, and there is no Vault setting. R2 is settled.
- OpenObserve source at 511456cd: `outbound_http.rs` says one pair of settings, `ZO_SSRF_ALLOW_LOOPBACK` and `ZO_SKIP_SSRF_CHECKS`, governs every outbound call made for a customer. `ssrf_guard.rs` `is_private_ip_inner` drops the whole 127/8 block once the flag is set. Enrichment URLs (`url_processor.rs`) and prompt webhooks (`prompt_webhook_delivery.rs`) call the same guard. `get_default_provider` exists, so `isDefault` has a reader.
- Repo: openobserve.hcl uses `network_mode = "host"` on orangepi4a. openfga.hcl is on the same node with `OPENFGA_HTTP_ADDR = 127.0.0.1:8080` and its header says it needs no key because only the node can reach it. Consul has ACLs with `default_policy = "deny"`, so OpenFGA is the exposed service. Bifrost is in Consul as `bifrost` at 192.168.2.50:8080, and `bifrost_virtual_key.openobserve` allows only ollama/deepseek-v4.1-flash. The parallel o2-ai shutdown plan (openobserve-agent-memory) keeps the Bifrost key, and this plan writes its own secret path, so the two do not collide beyond ordinary edits to the same files.
- 2.0 facts: P1 and P2 are separate causes. O1 is support and cannot ship alone. O2 is behaviour, needs O1 and fixes P1. The touches match the prose.

## Findings

- p1: `ZO_SSRF_ALLOW_LOOPBACK` opens loopback to every user-configured outbound call, not only to the provider. On orangepi4a that includes OpenFGA's HTTP API on 127.0.0.1:8080, which has no key. A user below admin who can create a webhook, remote scorer or enrichment URL could read or write the role tuples that OpenObserve enforces. That undoes the reason for running Enterprise with roles. The plan never lists this. Spike question: can OpenObserve's closed `o2_openfga` client send an OpenFGA preshared key? If so, turn on `OPENFGA_AUTHN_METHOD=preshared` and the loopback flag becomes safe enough. If not, find another way to reach Bifrost or have the operator accept the risk in writing. That is a revision, not a rethink.

## Notes

How to name the output keys in the judge template is already planned as a how-to page. It is not a risk.
