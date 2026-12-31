---
type: verdict
title: 'Verdict: trace-analyst-evals reviewer round 1'
description: 'reviewer verdict for round 1 of trace-analyst-evals: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-31T21:22:59+00:00'
slug: trace-analyst-evals
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The code does what the plan asks, and I found no way around the model, prefix, item or call limits, and no path by which unmasked trace text reaches the analyst's model or a log. The verdict is fail because the test behind row r10 leaves out two of the four cases the signed row names (f1). The other findings are small and need no second look.

## Checked

- Gates: `gate_stamp trace-analyst-evals` is green on fingerprint 264a9080: pre_commit, cli_tests and rows r1 to r17.
- Read in full: evals.go, budget.go, handler.go, report.go, digest.go, traces.go, tools.go, both new Go test files, the mint script, and the diffs of the push script, secrets.tf, the CLI tests, the docs and ADR 0087. Also the three spikes.
- Text leaks: `send` and `ask` keep only the HTTP status of an error, in the answer and in the log. `whole` returns raw text only to `copyItems`, which answers with counts. The preview's items and the experiment's rows are never decoded into an answer. Names, states and playground text are masked, and masked before they are cut.
- Models: the prefix is checked for the task, the saved prompt, each stored scorer and the playground. The provider id is looked up by exact name, the prompt version is pinned and the model is named in the task.
- Limits: the item count includes hidden items. The preview body equals the run body and pins the dataset version. The day's calls are written before the request. Locks cover both counts.
- Report run: `reporter` is built from the reading and memory tools only. The later `append` cannot change its slice.
- Grants: `AllowPut` is only on the analyst's dataset and prompt folder, there is no `AllowDelete`, and no eval job. Spikes 2 and 3 saw 403 on the operator's objects.
- Mutation tests in a copy outside the repo. `TestTheMaskIsTheGateways` fails in that copy without any change, because it needs the repo around it, so I counted only new failures. Counting a playground call after the run was caught. Removing either lock, and removing the scoring check from `running()`, were not (f3, f4).
- A probe in the same copy put a generic `sk-` key, a private key without its END line and a cut JWT in a call. All three were copied (f5).
- r18 (judgment): holds. The record names both amendments to ADR 0086, the grants, the rule for the report run, the operator's permission of 2026-12-31, the ban on `AllowPut` and `AllowDelete` on `_all_default`, the limits that only code holds, the steering risk and three rejected alternatives. It says that copies are permanent, which replaces the row's "until deleted" as measured.
- r19 (judgment): holds, except for the cost in f6. The README has the limits, how to hide an item, what stays, and that deleting the experiment removes its results. The component page has the grants, dataset and folder, and the how-to has the question to send. I found no page that still says the analyst changes nothing or only reads.
- Not checked: I did not run OpenObserve myself. What deletion does, and the states of a partly failed run, rest on the author's local runs.

## Findings

- f1: row r10 names four places for the secret: a model's output, a judge's reasoning, a playground answer and an HTTP 500. The test covers the last two and the experiment's name. The code does not read outputs or reasoning today, so nothing leaks now. Add both to the fake's experiment answer, with the secret in them. Blocking, because the green stamp certifies a masking case that nothing tests.
- f2: seed the item and the prompt, and seed all four between the two runs, as row r16 says. Not blocking: the push script has no code that touches items or prompts, and the second run is already checked to write nothing.
- f3: the fake goes from running and pending straight to completed and completed. Add a read with `completed` and `running`, and expect no mean.
- f4: run two copies at once near 200 items, and two spends at once near 300 calls.
- f5: also refuse when `secrets.Found` matches, and check `caller` and `made_by` with the same test. This goes further than the plan, which names only the analyst's pattern. It is worth it because a copy cannot be erased.
- f6: say in the README and the how-to that OpenObserve's retries of failed calls come on top.
- f7: write that an item is an unchanged copy of a call in which no known form of secret was found.

## Notes

- `test_the_analysts_login_cannot_change_the_operators_evals` checks the list in the test file, and only the second test ties that list to secrets.tf. Row r13 runs both, so it holds.
- A real ollama judge through the gateway is still untested, as the author says. The plan's check after the deploy covers it.
