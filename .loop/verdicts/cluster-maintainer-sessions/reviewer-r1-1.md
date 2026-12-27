---
type: verdict
title: 'Verdict: cluster-maintainer-sessions reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-sessions: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-27T05:36:07+00:00'
slug: cluster-maintainer-sessions
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. Every A2A run of the three agents sends one session per agent, caller and conversation, only agentgateway's clients send it, and the gateway keeps the text of a history whose message has no `content`. One small test gap remains, which needs no second look.

## Checked

- Gates: I ran `gate_stamp` myself. It is green on tree 1975a0ac: pre_commit, cli_tests, r1, r2 and r5, none cached.
- Correctness, by reading: `Execute` sets the session before it splits into `work` and `ask`, so maintainer tasks and questions both get it. The context reaches the model client and, through `recall`, the embedder. a2a-go 2.9.0 makes a context ID when the caller sends none. `url.PathEscape` leaves only characters that a header may hold, and keeps two conversations apart. The sandbox proxy filters no headers.
- Other services: GitHub, OpenObserve, Nomad and the agents' calls to each other still use `TokenClient`, which adds no session.
- r1: the tests assert the header for the same conversation, another conversation, another caller, odd characters, a maintainer task and question, the orchestrator, and an embedding call. In a copy, I switched the orchestrator back to `TokenClient` and its test failed as it should. I also removed the session from `Check`, and no session test failed (f1).
- r2: the test takes the rules and the pinned version from the repo, runs the real gateway, and compares the whole recorded history for a missing, empty and null `content`. The saved spike shows the old rule recording nothing in the missing case, so the test would fail without the fix.
- r3 (judgment): not checked. It needs the merged and deployed system. The code and the spike support it, but nothing here proves it.
- r4 (judgment): met. `.okf/components/openobserve.md` lists the cluster maintainer's agents among the callers that send a session, with the right format and source.
- Consistency: the new comments, docstrings and page text agree with the code.

## Findings

- f1: `Check` in `internal/maintainer/handler.go` sets its own session, because `maintainer check` does not pass through the A2A server. The only test near it passes a session in by hand and calls `Ask`, so the line in `Check` can be lost with green tests. The code is right today, and the scheduled check goes through the orchestrator and the server, which are tested. Not blocking: let a test call `Check` and look at the fake model's `Sessions`.

## Notes

- For r3: the test and the spike read the rules through the access log, not through a span. In the spike's access log the answer was there even before the fix, while its live check found both question and answer missing. Look at the answers as well as the questions after the deploy.
- Each diagnosis the orchestrator asks for gets a new context ID, so it shows as its own session of the diagnostician and is not linked to the orchestrator's.
- A caller may pick a very long context ID, which now becomes a header and could be refused by the gateway. Only known callers can do this, and only to their own call.
