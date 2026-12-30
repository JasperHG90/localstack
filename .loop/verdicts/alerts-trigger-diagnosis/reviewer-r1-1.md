---
type: verdict
title: 'Verdict: alerts-trigger-diagnosis reviewer round 1'
description: 'reviewer verdict for round 1 of alerts-trigger-diagnosis: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-30T11:35:08+00:00'
slug: alerts-trigger-diagnosis
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The path, the queue, the limits, the secrets and the wiring do what the plan says, and every gate and row is green. One defect blocks: taking links out before the filter lets copied log text through, which ADR 0077 and row r15 forbid. One doc sentence is now out of date.

## Checked

- `gate_stamp alerts-trigger-diagnosis`: green, fingerprint 48921b8a, with both gates and every row that has a command (r1 to r28 and r30), none cached.
- Read the whole diff, and in full `alerts.go`, `alerts_test.go`, `report.go`, `handler.go`, `hermes.go`, `server.go` and the orchestrator's `report.go`. The moved sender behaves as before.
- Rows: opened the tests behind r1 to r26 and r30. They drive the real handler with a made-up outside world, or parse the real deploy files, and assert their `fails_when`. The exception is r15, whose cases hold no log line with a URL in it (f1).
- Read the gateway proxy config, the agentgateway routes, the callers and tokens, the Vault writes, `hermes.hcl`'s start check, the push script, the board's playbook and its compose files. The playbook copies every field of the diagnostician's secret, so it needs no change.
- Ran a scratch copy of the Go package with added tests for copied lines with URLs and for odd links.
- r29 is a live check after the deploy. Not judged here. The way through the real proxy and agentgateway is still untried.

## Findings

**f1** (blocking). `diagnose` calls `reply(ctx, alerter, a.update(withoutLinks(answer)))` in effect. `copiedIn` needs five words in a row, or a whole line. `withoutLinks` replaces a URL with `(link removed)`, which breaks the run. I ran this with the log line `Error fetching https://ghcr.io/v2/private-app/tags timeout after 30s`, read through `search_logs` and copied by the model as its cause. Asked by `hermes`, the cause is withheld. In the alert report it is posted: `Cause: Error fetching (link removed) timeout after 30s`. `GET https://vault.internal/v1/secret returned permission denied` gives `Cause: GET (link removed) returned permission denied`. Log lines with a URL are common in the failures these alerts are about. The reason for filtering last still holds (removal can also join words into a copy), so the text must pass the filter both before and after links and the update line are taken out. Add a case for it to `TestAnAlertReportIsFilteredAsForHermes`.

**f2** (not blocking). `docs/reference/monitoring.md:111` says "OpenObserve and the watcher write to that one chat and nowhere else". The same page now says above it that critical alerts start a diagnosis. Limit the sentence to the bot, for example: the bot's token is used for that one chat only.

## Notes

- `messageId` is the alert's name and time, which is not unique. Nothing here relies on it: the server gives each message a new task, and the queue compares name and description.
- Links with an invisible character inside, and Markdown targets with two levels of parentheses, stay in the text but are no longer working links.
