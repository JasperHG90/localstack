---
type: verdict
title: 'Verdict: maintainer-reports-to-hermes plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of maintainer-reports-to-hermes: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-28T08:13:54+00:00'
slug: maintainer-reports-to-hermes
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: a signed `deliver_only` route on loopback behind one agentgateway path reaches Telegram without a model run, and opens nothing that ADR 0066 or 0069 closed. Four gaps would still make the ticket miss its goal or stop its deploy. All four can be fixed by revising the plan. No split is needed.

## Checked

Everything was checked by reading code, spike output and config. Nothing was run and the live systems were not touched.

- **Listed risk.** Spike 1 answers it: signed 200, unsigned, wrong or old 404, no model run. It stubbed the write to the chat's history and left open whether a retry with a failed delivery's id counts as a duplicate. Hermes's source answers the second point (p1). r8 covers the first.
- **Steerable text.** A release version must match `^v?(\d{1,3}(?:\.\d+)+)$`, component names come from `components.yaml`, links are GitHub's own `html_url` for a new issue or pull request, and a failed task's text is fixed by `server.go`. None of these carries a release note's words.
- **The path.** The orchestrator's proxy already lists `agentgateway.lab.orangecluster.nl:443` in live and board mode, and the sandbox allows reading any folder named by a `*_FILE` setting. The playbook copies every key of the orchestrator's Vault secret, so it needs no change. agentgateway and Hermes share radxa's host network, so a loopback listener is reachable. Nothing in the files searched under `deployments/` and `bootstrap/` uses 8644.
- **A way into Hermes.** Hermes also serves routes from its subscriptions file, `/health` and `/p/...` on that port. An exact path and method in agentgateway keeps those off the LAN. The gVisor runtime reaches only the internet and port 1934.
- **Session in OpenObserve.** The only cause found for a session the operator cannot see is the name: `server.go` builds the session from the card's name, `localstack-maintainer`. O3 fixes that.
- **Facts against prose.** Problems, goals, kinds and needs match. Touches do not (p4).

## Findings

- **p1**: `_handle_webhook` in `gateway/platforms/webhook.py` calls `_record_delivery_id` before `_handle_deliver_only`. The 502 path does not remove the id, and `_idempotency_ttl` is 3600 seconds. A made-up webhook in r3's test would not show this. One rule that fits: a new id after a definite failure answer, the same id after a timeout. Say in r1 which rare duplicate is accepted, and let the made-up webhook remember ids as Hermes does.
- **p2**: `compose.yaml` sets `DRY_RUN: "1"`, no file on top removes it, and the README's section on the board says it stays set. `OpenIssue` and `OpenPR` then return "dry run, nothing filed" or "nothing opened" in place of a link. `file_issue` takes only a title and a body, so code knows nothing else about an issue. The plan must say what a dry-run report holds. One way: `file_issue` also takes a component, which code checks against `components.yaml`. If the operator would rather have the maintainer file for real, that is their decision, and ADR 0072 names it as a reason to revisit.
- **p3**: Report and count a scheduled check that did not start, in fixed words and without the error's text. Also say what happens when the orchestrator itself restarts during a check: it keeps the job in memory only, so that run is never reported.
- **p4**: `refuses_faults("orchestrator", ...)` starts the real program with the settings listed in `images_test.py` and expects the sandbox's message. `settings.Load` runs first and would stop on the missing name. `just up` also needs the secret from `_credentials` and an address in the fakes that takes the report. Add the files to `touches`, and run the sandbox test before the deploy.

## Notes

If the orchestrator passes on the maintainer's answer as it is, the report is as trustworthy as the maintainer program. Checking each line's shape in the orchestrator would be cheap, but the plan does not break without it.
