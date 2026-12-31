---
type: verdict
title: 'Verdict: trace-analyst-evals plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of trace-analyst-evals: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-31T14:48:54+00:00'
slug: trace-analyst-evals
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works. The three spikes answer the three listed risks, and nothing found here means a rethink. The plan still has to be revised, because it leaves out risks that come from giving a trace reader the right to write and to spend: the conflict with ADR 0086, eval jobs that can score their own judge calls, and private trace text that is copied into a dataset and sent to other models. Its one outcome also hides two behaviours that can ship apart.

## Checked

By reading only. Nothing was run, and no live service was called.

- R1: spike 1's README and stdout. Two experiments ran and were compared under a custom role. It answers the risk. Its limits (fake model, 3 items) are stated, and the plan repeats that retries are not counted.
- R2: spike 2's README and stdout. 403 on every call tried against root's objects, and they read back unchanged. It answers the risk.
- R3: spike 3's README and stdout. A slot was rewritten, started, scored a span sent over OTLP, and was paused. Root's job and prompt held. It answers the risk.
- The analyst's code, login and ADR 0086 in commit cbebf9ef2.
- `scripts/openobserve_push_evals.sh`: it only walks files, so it never touches a slot or an `analyst_` object that has no file. The plan's claim holds.
- `scripts/openobserve_mint_service_login.sh`: it looks up only `dataset:@<name>`.
- The eval job files, the provider files, `.okf/components/openobserve.md` and `docs/reference/llm-gateway.md`.
- The diagnostician's login reads the `nomad` and `journal` log streams only, so judge reasoning in `_llm_scores` does not reach it or Hermes that way.

## Findings

**p1: the conflict with ADR 0086.** The record says the login "MUST read only the traces and the evaluation scores". This ticket adds rights to make scorers, score configs, experiments and prompts, to change a dataset and three jobs, and to run the playground. The record names this case under "Revisit when", but the plan does not mention the record and no outcome changes it. A test named in the `trace-analyst` eval, `test_the_analysts_login_reads_traces_and_scores_only`, pins the old grants, so it has to change too.

The record also accepts that text in a trace can steer the report. That was accepted for an agent that could only read. The same text can now steer what it creates, starts and spends. The plan should say what holds then: which limits are in code, whether the agent may start a job or an experiment during the scheduled run or only when the operator asks, and that no write tool takes a free URL or body. It should add an outcome for a new decision record, or for an amended one while 0086 is still a draft.

**p2: jobs that score themselves, and spending without a limit.** OpenObserve's judge calls go through agentgateway as the caller `openobserve`, and agentgateway traces them into the same `default` stream. The operator's own job `guard_input.json` therefore excludes `gateway_caller = openobserve`. The plan's three checks (known operator, filter not empty, rate under a limit) let through a job on "all model calls", which then scores its own judge calls. A rate cap alone does not stop this: the calls keep growing when the rate times the number of scorers, summed over the jobs that match, reaches 1. A filter that is not empty can also match every span, such as `gateway_caller != x`.

The daily call limit uses the count from `POST /experiments/preview`, so it covers experiments only. Eval jobs, which the plan itself calls the ones that keep costing, and playground runs have no limit on calls. The plan should make code add the exclusion of `openobserve` to every job, cap the scorers per job, and say what limits the calls of active jobs and the playground.

The analyst's own queries leave out only the caller `cluster-analyst`. Its experiment and judge calls arrive as `openobserve`, so they will show up in its daily counts as another agent's calls.

**p3: private trace text in dataset items and in other models.** "Try another prompt or model on the same inputs" means copying prompts or tool calls out of the traces into `analyst_items`. The plan never says so. Three things follow:

- Dataset items are kept for good. The existing feeder leaves out prompts in which a secret was masked, and those that hit the `secrets` policy, for that reason. The plan names no such rule.
- The analyst's model sees at most 200 characters of a tool call's arguments and 400 of its result, and never a prompt. So code has to copy the items, and the masking in `traces.go` runs on what the model reads, which does not cover that path unless the plan says it does.
- The operator allowed trace text to go to `ollama/deepseek-v4.1-flash`, and the `trace-analyst` plan says the same holds for this ticket. An experiment on another model, or a judge on the `agentgateway decisions` provider (which lists Gemini and Typesafe models), sends it elsewhere. The plan should name the providers and models the agent may use, and the operator should accept that list and the lasting copy as a listed risk.

**p4: O1 does not say what the prose says.** Two parts:

- It holds two behaviours. Experiments need the dataset, scorers and the call limit, and they reach G1 alone. Standing eval jobs need the slots, the filter checks and the list of active jobs in each report, and nothing in an experiment waits on them. Saved prompts can go with either. plan.split reads one behaviour and cannot see this. Most of the new risk (p2) is in the eval jobs, so list them as an outcome of their own. The operator asked for the full set, so this is about the order of shipping and drops nothing.
- `touches` misses most of the work. It has none of the Go code under `applications/cluster-maintainer/internal/analyst/`, although the prefix, checks and limits are there and the agent's instruction and card say it can only read and changes nothing. It has no file for the setup that makes the slots and the prompt folder, no `cli/tests/test_cluster_maintainer.py` and no decision record. The prose says the login script must learn to find a provider by name. It must also find the three jobs and the folder, because those grants are by id too.

## Notes

- `.okf/components/openobserve.md` says the operator's viking_search job never scored a search on its own. The likely cause, not proven, is that eval jobs see only spans that arrive from outside, and the tool-call rows are written inside OpenObserve. Spike 3 tested a span sent over OTLP. The tool-call rows are most of what the analyst reads, so an agent-made job on tool calls may stay active and score nothing. A spike can answer it: does an active eval job score a row that the `tool_calls` pipeline writes? If not, code should refuse such a filter. This limits what a job can score and does not break the plan.
- Spike 3 did not measure what share of spans a rate below 1.0 picks. The plan leans on the rate cap, so the same spike could count it.
