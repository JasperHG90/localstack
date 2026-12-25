---
type: verdict
title: 'Verdict: cluster-maintainer-hermes-answer reviewer round 1'
description: 'reviewer verdict for round 1 of cluster-maintainer-hermes-answer: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-25T23:43:12+00:00'
slug: cluster-maintainer-hermes-answer
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The structure is right: the code, not the model, picks what Hermes gets, and the kept conversation, task history and stream hold only that. But three ways still pass copied private text to Hermes, against G1 and the plan's "leaks nothing by copying". The first needs no hostile log line, only a model that writes typographic quotes. All three were reproduced over A2A with the real handler, in a copy outside the repo.

## Checked

- Stamp: `gate_stamp` is green on fingerprint 1d46ac9a, all gates and rows r1 to r8 and r10.
- `go test -race ./...` passes in a clone of the tree. `just test-memory` passes, and so does `just test-local TestLocalQuestionGetsAnAnswer`.
- Rows r1 to r8: I read each test against its fails_when, then broke the code 13 ways (each `seen.add` removed, secret check, lower case, escapes, run length 4 and 6, line length 2 and 4, saving the full answer in the conversation, the check on fix). A test failed each time.
- r9 (judgment): the README says what Hermes gets, names the four things that get through and tells the reader to start an old memory empty. Its rule "five words in a row from the logs" is not true until f1 is fixed.
- Other ways out: SendStreamingMessage, ListTasks with artifacts and GetTask hold no evidence. A failed run returns only the fixed sentence.
- Heading parser: missing, repeated, reordered and mid-line headings all fail to the safe side.

## Findings

**f1**, hermes.go:119 (`inOrder`). Answers that reached Hermes, each as the cause:

- line `password check failed`, answer: The log says “password check failed” again. With ASCII quotes the same answer is withheld. An ellipsis or em dash after `failed` also gets through.
- line `aa the disk of tenant blue ran full zz`, answer: It says “disk of tenant blue ran” there.
- a nine-word line copied whole with a no-break space in two places, or with zero-width spaces.
- line `level:error msg:disk user:bob path:data code:5 host:x9`, answer with a space after each colon.
- line `user;bob;login;refused;from;10.0.0.9;for;tenant;blue`, copied unchanged: it counts as one word.
- line with ANSI colors around `ERROR`, then `password check failed`, answered without the colors. The same for a line with a color on each word.
- JSON inside JSON, where the break is `\\n`.

Models often write curly quotes and no-break spaces by themselves. Listing more marks will miss the next one. Compare on letters and digits instead: drop ANSI codes and invisible characters, split on everything that is not a letter, digit or a mark inside an address, time or name, and treat a colon between non-digits as a separator. Add these cases to the test of r3.

**f2**, memory.go:273. Operator asks, the model reads the line and quotes it under Evidence. Operator asks again in the same conversation: the kept answer holds the line, no tool has returned it in this run, and `remember` saves it as the fact's text. Hermes asks, `recall` returns the fact, and the cause with the whole log line arrives. In my run the fact's evidence was `seen`; when the evidence repeats the line, recall catches it. A line the operator pastes into the question takes the same way. Fix: also check `remember` against the conversation's earlier messages, or add those to `seen` at the start of a run of a trusted caller.

**f3**, agent/tool.go:24 with api.go `Do`. OpenObserve answered HTTP 500 with a nine-word body, and Hermes received that body whole in the cause. The plan counts "what a tool returned in that run", and an error is returned to the model like any other result. The server itself keeps errors from callers because "it can hold addresses the caller has no use for". Fix: add the error text of the cluster tools to `seen`.

## Notes

- `cmd/fakes` unchanged is acceptable. The local run has no Hermes caller and its fake answer has no headings, so it shows only that operator and orchestrator still get everything. The Go tests over A2A carry the claim about Hermes.
- Good answers that are withheld: numbered headings without a colon (`## 1. Cause`), headings on their own line with CRLF, `Evidence (last hour):`, and any evidence line that holds `cause:`. All are safe, and the last follows from r5. Expect it to happen with real logs.
- A numbered list `1. Cause: A` / `2. Evidence:` leaves a stray `2.` at the end of the cause.
- A whole line of three or four words that a remembered fact's evidence holds among other words is not recognized as a whole line later. I count it as a piece shorter than five words.
