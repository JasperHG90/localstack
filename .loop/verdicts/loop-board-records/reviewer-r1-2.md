---
type: verdict
title: 'Verdict: loop-board-records reviewer round 1'
description: 'reviewer verdict for round 1 of loop-board-records: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-28T08:14:05+00:00'
slug: loop-board-records
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks and is safe to merge once four small findings are fixed. None needs another review. I found no way for it to duplicate issues, write every hour, leak an account or crash on the current ledger. Bodies are rewritten in place, so the text findings are cheap to correct.

## Checked

- Gates: I re-ran gate_stamp. It is green on fingerprint 1a3de3d7: pre_commit, cli_tests and r1 to r12. `kmctl check` passes.
- Real ledger: I rendered all 171 bodies. The longest is 7,801 characters. All 171 slugs match the marker pattern, so no issue can be missed and opened again. No body holds an account. The two email-like strings are lab service accounts from plan or spike text. All event logs are ASCII with no odd line separators, and there are no '#123' references or carriage returns.
- Hourly writes: the body depends only on the ledger. Read-only, GitHub's stored bodies hold plain line feeds, and recent hourly runs of the old version ended in 23 to 36 seconds, which fits a run that rewrites nothing. I did not read their logs.
- Archived cards: GitHub's schema has `archivedStates` on project items with ARCHIVED and NOT_ARCHIVED, and its default hides archived ones.
- Halfway stops: by reading the code. An issue that was opened but not closed is found by its marker and closed on the next run, and a missing card is added then. Fifty closed tickets need 200 to 300 writes at a second or more each, which fits 15 minutes.
- Rows: I read the tests for r1 to r12 against each fails_when. Mutations of the cap, the archived check, the archivedStates argument, the drop reason and the judgement link each failed a test. Linking the first verdict file instead of the last one failed none, see f1.
- r13, judged by reading both pages against the script: it holds. The reference page names the listed records, the cap of 50 and archived cards. The how-to says every ticket, quotes the log line correctly and says to repeat the run.
- ADR 0074 and the correction in ADR 0073 match the code.

## Findings

- f1: `found[-1]` ignores which verdict in the round the event is. Rounds with two verdicts exist in cluster-maintainer-deploy, cluster-maintainer-hermes-answer, cluster-maintainer-metrics, mlflow-removal, openobserve-alerts and tf-validate-offline, each with `-1.md` and `-2.md` files. Link the k-th event of a pass and round to `-rN-K.md`, and test it with two verdicts in one round. Not blocking: the fix is plain, a test can pin it, and the next run rewrites the bodies.
- f2: a reader sees 'pass, 5 finding(s)' for a review that closed all five. Count the findings whose disposition is open and say so, and update the Reviews row in docs/reference/github-actions.md.
- f3: GitHub's own Markdown renderer turned 'does a <model> span with <url>' into 'does a span with'. Tickets hit: llm-spans-identity, mlflow-bifrost, ov-save-skill, ov-sync-consumer, postgres-dynamic-credentials. Escape '<' in record text before the @ step adds its own comment. An entity or backslash shows literally inside a code span, so leave those alone.
- f4: correct the number in the comment.

## Notes

- The commit that docs-staleness-fix records (281a7e4fa) is not on GitHub, according to the spike. This can wait and needs no code change: it is one old ticket out of 171, the link shows the commit the ledger recorded, r1 asks for that link, and the plan's spike accepted it.
- ADR 0074's Decision says each record comes with a link. Packed reviews and spikes have none, which the reference page states.
- One malformed record stops the whole sync with an error. The ADR names that cost, and none exists on the ledger today.
