---
type: verdict
title: 'Verdict: openobserve-ollama-models reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-ollama-models: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T15:38:37+00:00'
slug: openobserve-ollama-models
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. The openobserve key allows ollama `*`. The push script reads Bifrost's `/v1/models` on that key through curl stdin, keeps the sorted `ollama/` ids as `availableModels`, and fails before the tunnel opens, or before any write, when the call fails, no ollama ids come back, or the default model is missing. bifrost.json drops its list. All gates and rows r1-r6 are green on my own stamp. One stale sentence remains in `.okf/components/bifrost.md`. It does not block. r7 is pending, and the plan for running it is sound.

## Checked

- gate_stamp openobserve-ollama-models: green, fingerprint 80393eb7…; pre_commit exit 0, cli_tests exit 0, r1 (1 test), r2 (2), r3 (3), r4 (5), r5 (2), r6 (1) all passed, none cached.
- Script: `printf` is a builtin, so the key never reaches an argv. The catalog call runs under `set -euo pipefail`, so curl `-f` failing or jq failing on a body without `.data` exits non-zero. All of this runs before the ssh tunnel and the POST/PUT. `jq -e 'index($m)'` on an array returns 0 for the first element, which `-e` treats as true, and null when the model is absent, so the default-model check is right at every position. jq `sort` orders strings by codepoint, the same as the test's expected order.
- Terraform: `null_resource.bifrost_ready.triggers.endpoint` is `http://192.168.2.50:8080`, with no `/v1`, so `$bifrost/v1/models` is the right URL. Referencing it adds the dependency on its own. The push still reads the key through `vault_kv_secret_v2.openobserve_bifrost`, which depends on the key resource.
- r1: the test pins `allowed_models == ["*"]`, `key_ids ["*"]`, one ollama provider config and the depends_on. It fails when someone names models.
- r2: the test compares the exact file dict, so it fails if availableModels comes back. It accepts `*` or the named model.
- r3: the test checks the exact sorted list with non-ollama ids dropped, and the catalog URL. The create and update tests compare `_want()`, which now carries OLLAMA_MODELS.
- r4: empty, no-ollama and no-default catalogs, plus a failed call, each assert a non-zero exit and no POST or PUT. The default-model message names the model.
- r5: the stub logs whether the bearer header arrived on stdin and refuses without it. The argv/stdout/stderr test covers every stubbed command, including the catalog curl.
- r6: asserts the bifrost_ready endpoint reference and no hardcoded IP in the provisioner.
- r7 (judgment): pending, not run. The builder held back because a plan from this branch would roll back openobserve-dex-signin's live, unlanded changes. That is a sound reason. To satisfy r7, the targeted apply must include both `bifrost_virtual_key.openobserve`, so the key widens, and `terraform_data.openobserve_providers`. Then GET providers, plus one scorer test on a non-deepseek ollama model, checks both P1 and P2. The code will produce that state, given spike 1's finding that the catalog holds 27 ollama ids on this key.
- r8 (judgment): passes. The openobserve.md component page and the how-to both say the provider offers every ollama model in the catalog, filled at apply time, that OpenObserve enforces availableModels, and that deepseek stays the default. The how-to keeps the four-section skeleton.
- Consistency: I grepped `.okf/` and `docs/` for deepseek/only-model claims. That found f1.

## Findings

- f1: `.okf/components/bifrost.md:107` says the openobserve key "names only `deepseek-v4.1-flash` on `ollama`". That is now false: the key allows ollama `*`, and the model provider uses it as well as the agent. A one-line docs fix, so it does not block.

## Notes

The leaked-key scope of the openobserve key widens to every ollama model. The operator asked for that, and the services.tf comment now gives the reason.
