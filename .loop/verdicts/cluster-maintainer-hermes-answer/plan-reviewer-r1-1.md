---
type: verdict
title: 'Verdict: cluster-maintainer-hermes-answer plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of cluster-maintainer-hermes-answer: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-25T22:36:54+00:00'
slug: cluster-maintainer-hermes-answer
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works: filter in code, per caller, before the answer leaves the
program. Three gaps in the filter's rule need a decision in the plan before
building. One lets whole short log lines through, one lets a withheld part out on
the next question, and one withholds the good answer for a recurring problem.

## Checked

By reading the code in the orchestrator worktree. No test was run.

- Other ways to the text over A2A. `server.go` emits one artifact with the final
  answer, and status messages without model or tool text. A failed run returns a
  fixed sentence. Tasks, `GetTask`, `ListTasks` and streaming serve those same
  events, and the task store shows a caller only its own tasks. A filter applied
  before the artifact is made covers all of them.
- Other agents. The orchestrator and the maintainer refuse `hermes`.
- Kept conversation. The session key holds the caller's name, so Hermes cannot
  open the operator's. `ask` saves the full answer, and tool results are not
  saved. See p2.
- Remembered facts. They are shared by all callers and reach a run only through
  `recall`, whose result is a tool result. See p3.
- Eight-word runs on tool output. Metrics are numbers and labels, and log hits
  are JSON with short fields around `body`, so an ordinary cause in the model's
  own words should not share eight words with them. `recall` is the exception.
- Word counts of seven invented, typical log lines, split on spaces: five had
  seven words or fewer. The line in `cmd/fakes/world.go` has nine, so the planned
  test would not show p1.
- What Hermes sees. The plan says a withheld part is replaced by a note that the
  operator can ask for it. That is enough to build.

## Findings

- **p1**: `dial tcp 10.0.0.5:5432: connect: connection refused` has six words, and
  `FATAL: password authentication failed for user "x"` has seven. Lines like these
  are what a model quotes as a cause. A password of an unknown shape in a short
  line passes too, since `secrets.Found` knows only certain token formats. Either
  also withhold a part that holds a whole log body, or a whole Nomad event
  message, whatever its length (with a small floor so that a one-word line does
  not match everything), or have the operator accept it by name in
  `Could invalidate this plan`, and make G1 and O1 say what is really promised.
- **p2**: Turn 1: the cause quotes a log line and is withheld. Turn 2: "repeat the
  cause" calls no tool, so there is no tool output, and the evidence section need
  not hold that line. Hermes gets it. The simplest fix is to keep in Hermes's
  conversation only what Hermes was sent. The model then has nothing older to
  repeat, and the comparison with earlier answers can go. Otherwise compare with
  everything dropped or withheld earlier. Add a two-turn test.
- **p3**: The instruction says "Call recall first" and to confirm a conclusion
  before repeating it. A confirmed, repeated conclusion is then a copy of a tool
  result. `remember` also returns the old fact's text when it refuses a duplicate.
  The plan must say how facts are treated. One way: compare with a fact's
  `evidence` only, and let `remember` refuse a `text` or `fix` that copies a log
  line from that run, since a fact saved in the operator's run reaches Hermes.
  That adds `memory.go` to `touches`. Add a test where Hermes asks about a problem
  the agent remembers.

## Notes

- The operator's decision covers raw lines and evidence. Paraphrased log text and
  short pieces are the plan's own reading, so they belong under
  `Could invalidate this plan` as an operator acceptance.
- No real model has answered yet in live mode. How often it quotes eight words in
  a cause, or misses the headings, is unknown. If the operator wants to know
  before building, a spike can answer: "over about ten real questions, how many
  causes and next steps does the rule withhold?" It must print counts only. It is
  not needed to pass this review.
- The filter keys on the name `hermes`. Shortening the answer for everyone except
  `operator` and `orchestrator` would fail safe on a misnamed caller.
