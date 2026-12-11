---
type: verdict
title: 'Verdict: openobserve-model-provider reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-model-provider: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:49:30+00:00'
slug: openobserve-model-provider
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. A provider file without a key or endpoint gets pushed on every apply, with the endpoint and the Vault key added. A socat sidecar listens on loopback, ZO_SSRF_ALLOW_LOOPBACK is set, and OpenFGA now requires a preshared key from one random_password, which OpenObserve sends. The gates are green when I re-run them, and the live evidence covers row r5. I found two non-blocking issues: the ADR leaves out one reach that the forwarder opens, and the argv test misses jq. Verdict: fix.

## Checked

- gate_stamp openobserve-model-provider: green, fingerprint 68549e98..., pre_commit exit 0, cli_tests exit 0, r1 3 passed, r2 3, r3 6, r4 4, r6 4.
- I read the whole staged diff: services.tf, secrets.tf, openobserve.hcl, openfga.hcl, bifrost.json, scripts/openobserve_push_providers.sh, both test files, ADR 0052, the how-to and the okf page diffs.
- Script: the root password goes through the printf builtin into curl -K - on stdin. The key reaches jq through the environment and lands in a body file sent with --data @file. A missing provider is POSTed and a present one is PUT by id. set -euo pipefail makes a refused write fail the run. The trap closes the tunnel. There is an implicit dependency on vault_kv_secret_v2.openobserve_bifrost through .name, plus an explicit depends_on nomad_job.openobserve.
- The spike citations hold: spike 1 records the masked auth and the in-place PUT, and spike 2 records the literal api_key.
- Forwarder target: null_resource.bifrost_ready's endpoint is http://IP:port, so trimprefix gives a host:port that socat accepts. I checked the Consul policy reason for the deviation in the comment and the plan.
- Bifrost behind the forwarder: bifrost.hcl sets enforce_auth_on_inference and governance auth_config, so loopback reach does not skip Bifrost's keys.
- Eval rows: r1 compares the file exactly and checks the model against the virtual key's allowed_models. r2 checks triggers_replace, depends_on, the arguments and the secret's value. r3 runs the real script against a fake API that checks the login on stdin, POST vs PUT, the other provider left untouched, and secrets kept out of stdout and stderr (but see f2 for argv). r4 checks the env, the static port, lifecycle, the digest pin, the loopback bind and the target wiring. r6 checks preshared in OpenFGA's server env, keys only from templates, api_token, and that both KV copies come from one random_password.
- r5 (judgment): I read /tmp/claude-1000/s/982613833943/scratchpad/verify_live.sh. It lists providers and needs Bifrost as the default, curls OpenFGA /stores from the node with and without the key and /healthz, runs one scorers/test, and needs success with a numeric valueNumeric. The reported results meet every fails_when clause: provider default on 127.0.0.1:18080, 401 without the key and 200 with it, valueNumeric 1.0, and a Bifrost log entry on the openobserve key for ollama/deepseek-v4.1-flash with 176 tokens matching. I accept r5 on that evidence. I did not change live state.
- Consistency: the openfga.hcl header, the bifrost_virtual_key comment, the component page, the orangepi4a node row and the summary line all match the new behavior. The how-to follows the four-section skeleton, which the gates enforce.

## Findings

- f1 (docs, non-blocking): ADR 0052's accepted risks, and the component page, should say that loopback also reaches Bifrost through the forwarder, gated by Bifrost's own inference and admin auth.
- f2 (test-strength, non-blocking): r3's argv check covers only the stubbed commands. jq's argv is unchecked, and jq is the one command near the key.

## Notes

- The live check left a score config named model-provider-check in OpenObserve's default org. It is harmless, but you may want to delete it.
- Because nomad_job.openobserve depends on nomad_job.openfga, a first apply keys OpenFGA before OpenObserve sends the key. Role checks fail for a short time until the OpenObserve alloc restarts. This has already happened live and needs no action.
