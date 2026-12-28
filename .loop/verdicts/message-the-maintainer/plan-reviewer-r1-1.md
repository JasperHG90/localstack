---
type: verdict
title: 'Verdict: message-the-maintainer plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of message-the-maintainer: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-28T11:07:37+00:00'
slug: message-the-maintainer
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break the plan. The one listed risk is settled by its spike, the path from Hermes to anything public stays closed at two places in code, and the facts match the prose.

## Checked

By reading code and records. I ran no tests and made no call to the live system.

- **Listed risk.** Spike 1 ran the lab's agentgateway image (v1.8.1) with one `backendAuth` expression. Named callers got their own token, any other name the shared one, and the caller's own Authorization header did not pass. A header stood in for `jwt.gateway_caller`. The live route already indexes its token map by that claim after a strict JWT check, so the gap is small.
- **Tokens.** `secrets.tf` makes one token per entry of `local.cluster_maintainer_callers`, so a shared `agent` entry gets its own. The `gateway_caller` claim comes from the infrastructure root's roles, so a caller cannot pick the name. Virtual keys do not work on this route, and the plan says a Vault token is needed.
- **Free text from Hermes.** The maintainer accepts from the orchestrator only `check` or `update` with an exact watched name, and its prompt uses its own copy of the name (`internal/maintainer/task.go`). A stray word that got past the orchestrator would be refused there before any model. The maintainer still refuses the caller `hermes`.
- **What other agents read.** The maintainer's answer is built by code (`answer` in `task.go`). The task store shows a caller only tasks under its own name, so the operator's diagnoses stay hidden from `agent`. The gateway blocks `ListTasks`.
- **P3.** `server.Config.Reply` already lets code change the model's answer, so the closing line has a place. `server.go`, where a task without a model must be added, is in O1's touches, and O3 needs O1.
- **Hermes's tool.** `ask_diagnostician` already uses the same sidecar and gateway, so a second tool at another path is the same shape.
- **Facts.** Problems, goals, outcomes and needs match the prose. The three outcomes share the fixed-request code, so I see no reason to split.

## Findings

None.

## Notes

For the builder, none of these blocks:

- The orchestrator holds no list of component names, and `TestOrchestratorSharesNoAgentPackage` stops it importing the maintainer's. Rows r2 and r10 need it to tell a component's name from other text. A shape check alone would let one unknown word from Hermes reach the maintainer, which r2 forbids. A list in a shared package would touch files the plan does not name.
- `result` in `orchestrator.go` can put the text of a client error in the answer, through `missed` and the returned error. It also knows only the newest job, and calls an ended job lost once the maintainer restarts. Other callers need an answer without error text, and with the last report while new work runs.
- `test_the_gateway_lets_hermes_ask_the_diagnostician_only` in `cli/tests/test_hermes_asks_diagnostician.py` fails once Hermes is on the orchestrator's list. The file is not in the touches.
- Hermes turns a plugin's tools on for every platform, so email, cron and A2A tasks can start a check too, not only Telegram. The plan's accepted limit, one check at a time, covers this.
