---
type: verdict
title: 'Verdict: message-the-maintainer reviewer round 1'
description: 'reviewer verdict for round 1 of message-the-maintainer: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-28T11:43:38+00:00'
slug: message-the-maintainer
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The main design holds: no text from a caller other than the operator reaches a model or the maintainer, and answers to them hold no error text or model words. One hole blocks. The callers that now share the name `agent` can read each other's messages, because the gateway's block on `ListTasks` can be passed. Three smaller findings need a plain fix.

## Checked

- **Gates.** I ran `gate_stamp` myself: green on fingerprint 552e84ca, both gates and rows r1 to r8 and r10. `go test -race` on `internal/orchestrator` passes in a scratch copy.
- **Rows r1 to r6 and r10.** I read each test the commands run. They assert their `fails_when`: model requests and maintainer tasks are counted, the marker texts include near misses, and the busy and unreachable cases are there. Row r5 compares the token expression as text, and leans on spike 1 for its behavior in the real gateway.
- **Row r7.** Green in my stamp. I did not read its tests line by line.
- **Row r9 is open.** It is judged after the deploy, and did not count here.
- **Text from other callers.** `task` in `request.go` returns a Task without a prompt for all of them. Only an exact `check` or a listed name goes on. The maintainer checks again in `task.go`, and still refuses Hermes.
- **Gateway tokens.** Known callers get their own token, the rest the one of `agent`, and no real caller may have that name (tested).
- **Shared name.** Tried in a scratch copy and in the lab's agentgateway image, offline. See f1.
- **Locks.** `start`, `result`, `state`, `lastReport` and `end` all take `mu`. No deadlock found. A report can wait up to 60 seconds behind a maintainer that hangs, under the tool's 90.
- **Deploy order.** Between the Terraform apply and the playbook, Hermes and the other agents get a 401. The operator's token does not change, so nothing that works today breaks.
- **Docs and ADR.** Read against the code. See f2, f3 and f4.

## Findings

- **f1** (blocking). The gateway checks `json(request.body).method`. Go's decoder ignores case in key names and takes the last match. The body `{"method":"SendMessage","Method":"ListTasks",...}` passed the route's rule in agentgateway v1.8.1, while a plain `ListTasks` got a 403. The orchestrator then ran `ListTasks` as `agent`, and returned the text another agent had sent. Before this change each caller had a name of its own, so the bypass showed nothing new. Fix it at the board, where the call is decoded: refuse `ListTasks` for the shared caller in `identify.Before`, or do not keep the message of a Task without a prompt. Add a test that sends the doubled key as `agent`.
- **f2**. `start_update` calls `o.start` with `"update "+in.Component` unchecked. In a scratch test the model's `web`, which is not on the list, reached the maintainer. The real maintainer refuses such a name, so no harm follows, but the ADR's MUST is not met. Check `o.components` in the tool or in `start`.
- **f3**. A new orchestrator says "The maintainer has done nothing since ..." while a check given before the restart still runs (shown in a scratch test). Say that this program has given it nothing since then. `result` also reports a task as lost without setting `ended`, so for up to 30 seconds the footer says "is working on" under "was lost". Set `ended` there too. The how-to's sentence "When the last line says that the maintainer is not working, nothing started" should cover the first wording as well.
- **f4**. The comment at the board's routes says an agent shows a caller only its own tasks. For `agent` that means the tasks of all of them. ADR 0076 names only the logs and the metrics as shared. Say in both what holds after f1 is fixed, including that a caller with a task's id can read or cancel it.

## Notes

- `lastReport` reads the state and the report under two locks, so work that ends in between gives "is working" next to its own finished report. One lock would close it.
- The task store never forgets. With more callers, and up to 1 MB per message, it can reach the container's 512 MB limit. The callers are the operator's own, so this is no finding.
