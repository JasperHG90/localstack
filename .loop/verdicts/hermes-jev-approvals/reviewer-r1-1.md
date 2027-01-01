---
type: verdict
title: 'Verdict: hermes-jev-approvals reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-jev-approvals: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T21:48:57+00:00'
slug: hermes-jev-approvals
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The code does what the plan says, and every failure I tried ends in a question, never in an approval. Two statements need a plain fix: a comment in `oidc.tf` that this change makes false, and ADR 0092, which does not say that the chosen model runs on Ollama Cloud.

## Checked

- **Gates.** I did not run a new stamp. The recorded one for this round's fingerprint (41221731) is green: `pre_commit`, `cli_tests` and rows r1 to r20 all exit 0, none cached. I ran both changed test files myself: 138 passed. `kmctl check` and `terraform fmt -check` pass.
- **Rows r1 to r20.** I read each test against its `fails_when`. They run the real setup script, the rendered job and the shipped hook, and assert what the rows ask. The loosened assertion in `test_the_plugins_come_from_the_pinned_commit` is covered by r2's exact list of two checksums.
- **`fetch`.** It runs as an `if` condition, so `set -e` does not end the script inside it, also in bash's POSIX mode. The steps for the Nous Research archive are the same as before. Cleanup now happens once, after both downloads.
- **The key in Hermes 1.1.2.** I ran the real gateway code with `multiplex_profiles` on, an invented key only in the process environment, and the profiles `triage` and `ship`. The main profile's scope and the launch scope return the key, and the plugin sent it as the bearer token. `get_secret` returns nothing for it in `triage` and `ship`.
- **The shipped hook in that setup.** 402, 503 and a refused connection each gave "escalate", and Hermes logged no attempt to fall back. Without the hook it logged that it tried the fallbacks. My stand-in chat model got no request in either run, so spikes 4 and 7 remain the proof that the fallback would otherwise approve.
- **Missing key or plugin.** An empty key means no Authorization header and a refusal by the gateway. Spike 7 covers a missing key and a missing plugin. Both end in a question.
- **A DENY from the model.** `_smart_gate` still asks when a person is present, and refuses otherwise. That matches the pages.
- **Terraform's order.** The Hermes job takes the secret's path from the resource, so the key's copy exists first. Hermes may start before the gateway knows the key. Until then marked commands become questions.
- **First deploy with a failed download.** The `config` task prints a WARN line, Hermes starts, and each marked command becomes a question.
- **Other readers of `HERMES_YOLO_MODE`.** None are left in the repository outside the test. One comment still describes it (f1).
- **r21, by reading `.okf/components/hermes.md`: holds.** It names the model, the question when the model does not approve or cannot be reached, and every kind of command that is not judged. The old sentence on YOLO mode is gone.
- **r22, same page: holds.** It names the background command, the scheduled job and the unchecked run that follows.
- **r23, by reading ADR 0092 and the diff of ADR 0066: holds.** All required points are there, and ADR 0066 only gains a dated correction.
- **Repo rules.** No new `.tf` file, and no client or personal data in the diff.

## Findings

- **f1**: `deployments/infrastructure/oidc.tf` line 697 says "The dashboard drives an agent that runs in YOLO mode with a Nomad token and a GitHub PAT". Drop the YOLO part, as `.okf/components/hermes.md` does. It is a `###` comment outside any heredoc, so the edit changes no state.
- **f2**: `deployments/applications/services/agentgateway/providers.yaml` sends `ollama/` to `https://ollama.com/v1`, and `docs/reference/llm-gateway.md` calls it Ollama Cloud. A reader of ADR 0092 would conclude that commands stay in the lab, and the operator is about to accept that record. Say that Ollama Cloud sees each judged command, and give the real reason against TypeSafe, for example that it would be one more outside party.

## Notes

These ask for nothing.

- The plugin also writes each judged command, redacted and cut to 600 characters, to `jev-approval-decisions.jsonl` in Hermes's data folder. ADR 0092 names only the gateway's traces.
- "26 seconds at most" holds for the failures tried. Spike 4 saw an endpoint that sends its answer byte by byte take 46 seconds.
- After `Session` or `Always` on a question, later commands of that pattern are not judged.
- ADR 0081's context says "Hermes runs without approvals". It stays true for the tools that record is about.
- At the live check, look in Hermes's log that `approval_no_fallback` loaded.
