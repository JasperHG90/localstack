---
type: verdict
title: 'Verdict: cluster-maintainer-orchestrator reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-orchestrator: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-25T22:50:48+00:00'
slug: cluster-maintainer-orchestrator
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The Go side holds: from the caller `orchestrator` I found no A2A route for free text to the maintainer's model, and no route back for the model's words. But the local run hands the orchestrator a second identity at the maintainer, the operator's own token, and that identity may send free text. That undoes the split the ticket exists for, so this round fails on f1. The other three findings are small.

## Checked

- `gate_stamp`: green, fingerprint ad2921d67eed. Both gates and all 17 command rows passed.
- Read every changed file, and the a2a-go v2.9.0 handler, local manager and executor factory.
  - A message to a running task is refused as already in progress, and one to an ended task as terminal. A new message always goes through `Task`, streaming or not.
  - Message and request metadata, the context ID and extra parts never reach the prompt, which is a constant or a name from `components.yaml`. Push configs are not supported.
  - Executions run in a detached context, and the library's inactivity limit is off, so 45 minutes holds.
- The answer: only fixed text, a count, and GitHub's `html_url`, also when a run fails. The model's words go to the log.
- `last` is guarded by a mutex across the look and the send. Calls to the maintainer are limited to 30 seconds each, so nothing hangs on it.
- Schedule: it compares the UTC wall clock every 10 seconds, so a jump back within the same minute does not repeat the check, and a jump over the minute skips it.
- Mutations in a copy, all caught by the row's test: local time for UTC, no `last` check, no weekday, no minute, more than one part allowed, no `only`, not the newest version, 8 minutes for 45, a blocking send, no refusal of Hermes, and the model's words added to the answer. The mutation for r7 (no time kept for the answer) hung until I stopped it, so it did not pass, but I have no failure line for it.
- `go test -race` on `internal/orchestrator` and `internal/maintainer`: one race, in test code only (f4). The one other failure was the pin test, which needs the repository around it.
- r13, by reading: the container diagram shows the orchestrator, its proxy, the operator's arrow, and the ways to the diagnostician, the maintainer and agentgateway. Hermes points only at the diagnostician. Nothing leads from the orchestrator to GitHub or OpenObserve. Both diagrams match `compose.yaml` and the settings, and the "planned" note is gone. The row passes.

## Findings

**f1** (blocking). `_credentials` starts every agent's `callers` file with the one line from `caller/callers`. So `/secrets/callers`, which the orchestrator may read, holds `operator:TOKEN`, and the maintainer accepts that same token as `operator`, who is not held to fixed tasks. The orchestrator's proxy passes `maintainer:8080`. I started the stack from a copy and sent "web was killed on node-1, file that" to the maintainer twice, from the `ask` container:

- with the orchestrator's maintainer token: `TASK_STATE_REJECTED`
- with the token in `local/fakes/orchestrator/callers`: accepted, logged as caller `operator`, and the model ran and "filed" two items in the dry run

The model has no tool that reads the file, so this needs a program turned against us, which is the case ADR 0070 is written for. Local runs are always dry, so nothing goes public today. A deploy that copies this layout would be open. Give the operator a different token for each agent, or at least one for the orchestrator that the maintainer does not know, make `ask` pick the right one, test that no token in the orchestrator's folder is known to the maintainer under another name, and say so in the README beside the note on the name `orchestrator`.

**f2** (not blocking). `Check` tries once. With an update still running, or the maintainer refusing the connection, I got one INFO line and no check until next week. After the second case `maintainer_result` says "Nothing was given to the maintainer since this program started." Either try again for a while or let the result tell it. At the least, correct the README line, which names only the orchestrator being down.

**f3** (not blocking). `maintainer` started with `DIAGNOSTICIAN_TOKEN_FILE` and `MAINTAINER_TOKEN_FILE` set gets past its settings and stops only at my made-up listen address. The diagnostician's token is a way to private logs, so adding these names to the `Forbidden` lists is better than rewording the sentence.

**f4** (not blocking). Row r12 asks that the fake model gets no request. The scheduled `Orchestrator{Maintainer: client}` has no model, and `model` is from a separate fixture. Today `Check` cannot reach a model, so the behavior is right and only the assertion is empty. Making `sent` an atomic ends the race.

## Notes

- An update task limits only `open_update_pr`. The model can still file issues or documentation changes in it, as in a check. The plan and r15 ask for no more.
- After a restart of the orchestrator it no longer knows of a running check and can start a second one beside it. The maintainer does not stop that itself.
