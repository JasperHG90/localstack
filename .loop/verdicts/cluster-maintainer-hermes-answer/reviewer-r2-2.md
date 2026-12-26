---
type: verdict
title: 'Verdict: cluster-maintainer-hermes-answer reviewer round 2'
description: 'reviewer verdict for round 2 of cluster-maintainer-hermes-answer: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-26T00:08:21+00:00'
slug: cluster-maintainer-hermes-answer
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All three findings sent back are fixed. I repeated each round 1 attack over A2A with the real handler and none reaches Hermes any more. What I could still get through (f4) needs an unusual encoding in the log line, or a model that alters the copy. It is hardening and can wait, for the reasons given under f4.

## Checked

- Stamp: `gate_stamp` is green on fingerprint 78742657, all gates and rows r1 to r8 and r10.
- `go test -race ./...` and `just test-memory` pass in a clone of the staged tree.
- All 12 round 1 copies (quotes, dashes, no-break and zero-width spaces, key:value, semicolons, ANSI, nested JSON) are withheld. So are new ones: a table, a Markdown link, underscores or dots for spaces, and `^[[31m` colors.
- A cause in the model's own words about the same log line still arrives, and Hermes can have a clean answer repeated.
- I broke the new code in 12 places: `told`, the evidence lines, the HTTP prefix, colors, ids, the second reading, the word count and each `failed` call. Eleven were caught, see Notes for the other.
- The server change keeps the order safe: the messages passed to `Begin` are the ones the model reads.

## Findings

**f1**, resolved in hermes.go, `readings` and `copied`.

**f2**, resolved in memory.go and handler.go `begin`. In a second question of operator and of orchestrator, `remember` refused the earlier log line both as text and as a fix.

**f3**, resolved in tools.go. The HTTP 500 body is withheld, and a cause that only says OpenObserve answered HTTP 500 still arrives.

**f4**, open, hardening, not blocking. These still got through:

- line `⚠️ password check failed`, answer without the emoji. The emoji's variation selector is a mark (`\pM`), so it becomes an atom of its own, and the line no longer matches whole. In the middle of a longer line it breaks the run the same way.
- colors logged as the text `\e[31m`: the `e` stays behind as a word.
- `the%20disk%20of...` and `the&nbsp;disk&nbsp;of...`, answered with plain spaces.
- an accented letter written as one character in the log and as two in the answer.
- a clean log line, answered with zero-width characters both inside a word and between two words. Neither of the two readings undoes that mix.

Why it can wait: in the first four the log line itself must have an unusual form, and the model must then rewrite it. The last needs a model that a log line has steered into disguising its copy. Such a model could as well say the line in other words, which the plan accepts, so closing this case would not take a way out from an attacker. Cheap to close now: drop variation selectors, and let the color pattern accept `\e`.

## Notes

- The four known limits are acceptable. A short line saved from an answer where it stood among other words is a piece shorter than five words, which the plan accepts.
- An answer that quotes a metric name of five parts, such as `nomad_client_allocs_memory_rss`, is withheld when the metric was queried. That is safe, but it will cost Hermes some good answers. Watch for it in real use.
- The claim that every deliberate break is caught is off by one: with `failed` removed from the `/v1/jobs` request, all tests pass, because the fake fails `/v1/nodes` first. The code there is right.
- 200 log lines of 20,000 repeated words each took 20 seconds to check. Real lines are far from that, and the run timeout is 8 minutes.
