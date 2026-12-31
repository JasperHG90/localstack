---
type: verdict
title: 'Verdict: loop-judgements-dataset reviewer round 1'
description: 'reviewer verdict for round 1 of loop-judgements-dataset: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T10:39:43+00:00'
slug: loop-judgements-dataset
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The feeder's third query, item shape, grants, jobspec and docs do what the plan promises. I found nothing to fix. The live OpenObserve was not queried, and the docs say so.

## Checked

- Gates: `gate_stamp loop-judgements-dataset` came back green, with pre_commit, cli_tests and rows r1 to r16 all exit 0 and nothing cached.
- Templating: I rendered the jobspec with terraform's `templatefile` and parsed it with `nomad job run -output`. The embedded template equals `feed.py` apart from surrounding whitespace, so the SQL's backslashes survive. It holds no double opening brace for consul-template to expand. The env block carries `LOOP_DATASET` and `LOOP_LOOKBACK_HOURS`.
- Query: the six names match `points.py` in the installed loopctl. The pattern matches what `gateway.yaml` writes (`toJson(toJson(answers))`). A name quoted inside an answer's own text is escaped more deeply, so it does not match.
- Rows r1 to r15: I read each test against its `fails_when`. In a scratch copy I broke `feed.py` six ways: no path condition, names matched in the input, no masked filter, the quote companion added, no span id in the metadata, and the input as a string. Tests failed for each one.
- Row r17, judged by reading the three pages: `docs/reference/llm-gateway.md` gives the provider block, says the key must be set where loopctl runs, gives the check after the apply, and says the answer is the model's guess until a person corrects it. I compared this with loopctl's config model, client and plan lint code, and it agrees.
- Order of the apply: the evals push makes the dataset, then the login script grants on it on every apply, then the job is registered.
- Failure order: the judgement step runs last, so its failure does not stop the other two datasets.
- Diagram: the exported PNG shows the new label.

## Findings

None.

## Notes

- `[[judgements.provider]]` needs `schema_version` 1.1 or later in `.loop/config.toml`. The reference page does not say so, but loopctl's refusal names the fix.
- A judgement whose text only mentions `<masked>`, such as this ticket's own plan, is left out too. The plan accepts that.
- One span whose messages do not parse would stop the judgement step until it leaves the 7-day window. The gateway writes both fields itself, so I see no input that causes it.
