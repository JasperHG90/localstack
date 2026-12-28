---
type: verdict
title: 'Verdict: maintainer-reports-to-hermes reviewer round 1'
description: 'reviewer verdict for round 1 of maintainer-reports-to-hermes: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-28T10:03:51+00:00'
slug: maintainer-reports-to-hermes
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says and can be committed after three plain fixes. None needs another review. I found no way for a model's or a release note's words to reach the report, and the retry and id rule matches Hermes's source.

## Checked

- **Gates.** `gate_stamp` ran on this tree, fingerprint `86915c05`: green, with both gates and rows r1 to r8 and r10 passing. r9 is a judgment row for after the deploy, so I did not judge it.
- **Text that can be steered.** The report is the orchestrator's fixed words plus the text of the maintainer's task. For the caller `orchestrator` that text is `answer()` or a fixed failure sentence. Component names must match `components.yaml` exactly. A version must be a listed release that passes `releaseTag`. Links are GitHub's `html_url`, which holds a number and no title. An `update X` that the maintainer rejects starts no watch, so the orchestrator's model cannot put its own component text in a report. A model still picks which items appear and in what order.
- **Goroutines, locks and contexts.** `watch` and `send` run without `o.mu`, the counts have their own lock, and `WithoutCancel` drops the caller's deadline. Both loops end: one hour to watch and one to send. `go test -race -count=5` on the orchestrator package passed in a scratch copy.
- **Hermes's webhook source.** It records the id after the signature check, the rate limit and parsing, and before delivery. So a 404 or 429 burns no id and a 502 does. The orchestrator signs every try anew, so the 60 tries pass the timestamp check. One try a minute is under the limit of 30. The same id is reused for under an hour, which is inside Hermes's memory. An answer lost while Telegram then fails would count as delivered; the 280 second timeout is there for that.
- **Gateway.** The route matches one exact path and POST, and has no retry policy.
- **Order of deploy.** The how-to applies Terraform before the playbook. If the playbook runs first, the orchestrator still starts, because the sandbox opens folders and the secret is read per request. The reports then fail with a log line until the file arrives.
- **Tests against broken code.** I broke `report.go` five ways: no new id after a refusal, a new id after no answer, failed reported as completed, no end to the retries, and no count. A named test failed each time. `TestOneRunHasRoomForAWeekOfUpdates` only checks a constant, but `TestIssuesAreNotRepeatedAndStrangersAreNotQuoted` files up to that constant, so r10 holds together.
- **Limit of 20.** It is still enforced per run, before the write. The limit of 60 model turns is unchanged. According to the briefing, the check of 2026-12-28 tried 12 writes under it and only the limit of 4 stopped 8 of them. So I see no defect there, and r9's check after the deploy is where a real run shows it.
- **Repository rules.** Read the ADR, README, reference pages and component pages against the code. I found no client data in the diff.

## Findings

- **f1** (not blocking): `spend` drops a repeat of the same words, so different issues about one component, or about no component, become one line. I filed 25 issues in a scratch test: four different ones over the limit showed as one line. The error also says "leave the rest for the next one", which invites the model to stop before it tries the others. Suggested fix: tell the model to call the tool for each remaining item so that the report names it, and tell items apart by title inside the code while printing a count. Otherwise make README line 284 say less. It can go without a second look because the limit is now well above what a check found, and the main case, updates of different components, is named.
- **f2** (not blocking): `record` returns on an error and keeps nothing, so a refused write leaves no trace in the report. The how-to asks for a GitHub token that can only read. If `DRY_RUN` is turned off with that token, every write fails and the report says that nothing was filed. That is the silence this ticket is about. Suggested fix: keep the item's words in a third list, without the error's text. It can wait because the board runs dry and this ticket leaves it so. Fix it before the operator turns `DRY_RUN` off.
- **f3** (not blocking): `deployments/infrastructure/services/haproxy.hcl` line 167 sets 600 seconds for the agentgateway backend. The 280 seconds are still safe, only the reason is wrong.

## Notes

The metrics reach OpenObserve only after the infrastructure root is applied too, since the keep rule is in `prometheus.yml`.
