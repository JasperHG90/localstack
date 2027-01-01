---
type: verdict
title: 'Verdict: hermes-jev-approvals plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of hermes-jev-approvals: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2027-01-01T20:16:39+00:00'
slug: hermes-jev-approvals
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works, and R1, R2 and R4 are settled by their spikes. R3 is not fully settled: one failure, HTTP 402, still lets Hermes's chat model approve a marked command from a chat. A small in-repo hook that spike 5 already tried closes it. The touches also miss two files.

## Checked

- Read the plan, its facts, the six spikes, the plugin's provider code, Hermes's approval/gate.py, approval/smart.py, approval/context.py and the fallback code in agent/auxiliary_client.py, the Hermes job, the gateway's key code and the diff of pull request 282.
- Ran a copy of spike 5's driver, kept in the scratchpad, with more cases. It used the real Hermes 1.1.2 and the pinned plugin, an invented endpoint and a chat model that always says APPROVE. The variant was `chain`, which is the plan's setting without the retry setting, with two calls per case:
  - "escalate", and no request to the chat model: no DNS name, 503, 429, 400, 401, 403, 500, 502, 504, a 200 with HTML, a 200 without answers, the key missing from the environment, and the plugin's folder missing.
  - "approve" by the chat model: 402.
- The variant `hook` of spike 5 on 402, a refused connection, 503 and a missing plugin: "escalate" each time, and no request to the chat model.
- Download fails: on a first deploy the provider is unknown, and Hermes escalates each marked command. It does not fall back to the chat model. On later deploys the old copy stays, as in pull request 282.
- Key: Terraform can write the copy below `default/hermes/`, which the job's role can read. A missing or wrong key ends in a question to the operator.
- Turns: the gate's code agrees with the plan's table. Hermes Desktop's chats set the gateway and ask flags, so they are judged and asked too.

## Findings

- **p1**: Hermes treats 402 as a payment error. It then skips every chain entry of the same provider and goes to the main agent model (`_ladder_provider_fallback` and `_try_main_agent_model_fallback`). The log said "payment error on typesafe-jev - falling back to main agent model". `ollama/clef:27b` is on Ollama Cloud, a paid service, and the gateway's retry codes do not include 402, so a 402 would reach Hermes as it is. I did not check whether Ollama Cloud sends 402 for this model. Fix: use the hook `transform_api_error_classification` from spike 5, alone or beside the entry, or another setting shown to hold for 402. The guard test needs 402 as a case, and the prose and R3 need to match. A hook plugin of our own also needs its name in `plugins.enabled`, and its files in the touches.
- **p2**: O4's text says "a decision record", and the repository's rules want a new draft record here, because an accepted one is not rewritten. Name it with `new:` in the touches, and keep 0066 only if it gets a dated correction. In pull request 282, `test_the_plugins_come_from_the_pinned_commit` asserts `checked == [ARCHIVE_SHA256]` over all of `hermes.hcl`. Add that test file to O1's touches.

## Notes

- G1 says a risky command from a chat runs only after an approval. With `unattended_mode: approve`, a turn that Hermes starts in that same chat after a background process or subagent ends runs marked commands at once (spike 6). So a model that was refused can start a background command and run the refused one in the next turn. A scheduled job gives the same way round. The table says so and the operator chose it, so this is no finding. G1 and O4's pages should name the exception, and the operator should hear it in these words.
- "Session" or "Always" on a question covers the whole pattern, so later commands of that pattern are not judged. "Always" lasts until the next deploy writes `config.yaml`.
- The plugin takes its key's name from `plugins.entries.jev-approvals.settings.key_env`. A `key_env` or `api_key` below `auxiliary.approval` makes Hermes skip the plugin. The plan does not say this, and a test of the settings should.
- No spike read the key inside the gateway with `multiplex_profiles` on. It fails towards a question, and O1's live check would show it.
- `.okf/components/hermes.md` says that Hermes runs with `HERMES_YOLO_MODE=true`. O4 already covers that page.
