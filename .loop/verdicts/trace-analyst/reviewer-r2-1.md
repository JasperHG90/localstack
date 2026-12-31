---
type: verdict
title: 'Verdict: trace-analyst reviewer round 2'
description: 'reviewer verdict for round 2 of trace-analyst: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T14:27:05+00:00'
slug: trace-analyst
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

All six findings sent back are fixed, and I found no way for private trace text to be saved without the flag. One new sentence in ADR 0086 understates the risk it names (f8). It is a plain rewording and need not come back to me.

## Checked

- **Gates.** `gate_stamp trace-analyst`: green, fingerprint 61e391be59dc..., both gates and all 36 rows with a command, none cached.
- **Diff.** Read every difference between the round 1 and round 2 trees under `applications/cluster-maintainer` and `deployments`, and ADR 0086 as it now stands.
- **Mutations in a scratch copy.** All were caught: the status query cut to one row, ids read from the whole question again, `OwnEvidence` removed from the analyst, and `f.Copied` ignored in recall.
- **The mutation you asked for.** Without `!m.Terms.OwnEvidence`, with the real Grafeo library, `TestRecalledEvidenceIsPrivateWhenItHoldsACopy` and `TestARememberedCauseReachesHermes` fail. By reading, the second needs no Grafeo, so the ordinary tests should catch it too.
- **Private text without the flag.** In a probe, evidence that copied a trace line quoted by an earlier answer in the same conversation was flagged. So was evidence copied again from a recalled fact in another conversation. The report then withheld the line. Messages too old to be noted are not shown to the model either.
- **Facts saved before the field existed.** With the real library I wrote a fact without `copied` and reopened the graph. Recall and the export read it without an error, and for an agent without `OwnEvidence` its evidence still counts as shown.
- **r37 (judgment): still holds.** The record keeps the reason, the rejected alternatives, the permission of 2026-12-31, the requirements, and that the program's own masking is the only protection to count on and knows known formats only.
- **Not checked.** I ran nothing on the live OpenObserve. The live counts for f4 and the live run of the `ROW_NUMBER()` query are the builder's report. The scores query has not run live at all.

## Findings

- **f1, resolved.** `remember` stores whether the evidence copies shown or told text, and recall counts evidence as private only then, for the analyst alone.
- **f2, resolved.** Known ids come from the `trace_id` column in `traces.search` and from kept reports, which passed the same filter. Arguments, results and session ids add none.
- **f3, resolved.** The ADR and the comment in `traces.go` now say that the gateway masks the same formats too.
- **f4, resolved.** `modelCalls` takes rows that name a model, and refused ones on the model route. A test holds the condition on every such query.
- **f5, resolved.** The dashboard's description names the analyst.
- **f6, resolved.** The fake honors the size, and the one-row mutation fails.
- **f8, open, not blocking.** Say what a false refusal does: later reports can leave the finding out until the operator corrects it. The rest of the sentence is right.

## Notes

- f7 was deferred at the close of round 1 and is not judged here.
- Try the scores query with the analyst's own login after the deploy. If it fails, the report still goes out and tells the model that the scores are missing.
- `trace_id` values are no longer cut to 120 characters. The tracing protocol fixes their length, so I do not count this as a finding.
