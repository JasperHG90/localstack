---
type: plan
title: 'Plan: trace-analyst-evals'
description: "When the operator asks for it, the trace analyst makes scorers, score configs and prompts in OpenObserve and runs an experiment with them to test an improvement."
slug: trace-analyst-evals
tags:
- plan
epic: trace-analyst
depends_on:
- trace-analyst
priority: 2
schema_version: '2.0'
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:56:09+00:00'
---

# trace-analyst-evals

Relayed from: none

## Intent

`trace-analyst` sees what goes wrong. The operator also wants it to make evaluations of its own and
run experiments to improve things: score a kind of call, try another prompt or model on the same
inputs, and say which did better.

**What it can make.** Score configs, scorers, saved prompts for the playground, dataset items and
experiments. Eval jobs, which keep scoring new spans until someone stops them, are the ticket
`trace-analyst-eval-jobs`. The two can ship apart.

**Only the operator starts one.** The daily report reads text that any caller wrote, with nobody
watching, so that run gets no tool that writes to OpenObserve. It can propose an experiment and say
how many model calls it takes. The tools that make things exist only in a conversation with the
operator, the only caller the gateway lets in. Text in a trace can still steer such a conversation.
What it can then do is bounded: objects with the prefix `analyst_`, the models on the list below,
and the limits on calls. It changes no agent, prompt or model in use.

**This changes a decision.** ADR 0086 says that the analyst's login reads only traces and scores.
A new record amends that requirement with the grants below and the rule that the report run cannot
write. The test `test_the_analysts_login_reads_traces_and_scores_only` then holds the new list.

**Where the evals are stored.** In OpenObserve, not in git. The files in
`deployments/applications/openobserve/evals/` stay the operator's. `scripts/openobserve_push_evals.sh`
never deletes an object without a file, so an apply leaves the agent's alone. An eval worth keeping
is one the operator copies into git. A pull request for that is part of the deferred work.

**Trace text in the dataset.** An experiment needs inputs, so parts of real prompts and tool calls go
into the dataset `analyst_items`, which is a file in git like the others and starts empty. Traces
expire and dataset items do not. So code, not the model, copies an item: it takes a trace id, reads
the span itself, masks it with the analyst's pattern, and leaves out an item in which that pattern
found a secret, as the dataset feeder does. It stops at 200 items in all. On 2026-12-31 the operator
allowed these masked copies of whole prompts and tool calls to stay until deleted. The operator's
login can delete them. The README says how, and whether the text stays in the results of an
experiment that used the item, which the build checks on a local OpenObserve.

**Which models get that text.** Code allows only models whose name starts with `ollama/`, for the
experiment and for the judge, through the provider `agentgateway`. These run outside the lab. Asked
on 2026-12-31 which models may get whole masked prompts, the operator answered any ollama model. That
is wider than ADR 0086, which names one model and a report with short pieces of tool calls, so the
new record states it. The daily report keeps its own model and limits. The decision provider, which also reaches Gemini and Typesafe, is not
granted to the login.

**Limits on calls.** `POST /experiments/preview` gives the number of model calls before anything
runs. Code refuses an experiment over 100 calls, and a day over 300, counted in a file that survives a
restart. OpenObserve's own retries are not in that count. A playground run is one call and counts too.
OpenObserve makes the calls under its own caller name, `openobserve`, so they show up in the next
digest. The digest says how many of them the analyst's experiments made.

**What its login may do.** It gets 403 on every change to the operator's evals, as long as the role
never holds `AllowPut` or `AllowDelete` on `_all_default`. It can read the operator's scorers and use
them. A login may add items only to a dataset granted to it by id, and prompts only in a folder
granted to it, so both are made up front. It cannot change a scorer it made, so a changed scorer is
a new one under a new name. The role does not know the prefix, so only code holds that. The grants
and the routes are in spike:trace-analyst-evals/1, spike:trace-analyst-evals/2 and
spike:trace-analyst-evals/3. `scripts/openobserve_mint_service_login.sh` finds a dataset by name but
not a provider or a prompt folder, so it learns both.

It works when the operator asks for an experiment that a report proposed, the analyst answers with
both scores and the number of items, and the operator can open its dataset, scorer, prompt and run in
OpenObserve.

## Problems

- P1: The agent can say that something goes wrong, but cannot measure it or test whether a change would help.

## Goals

- G1: Proposals to improve an agent come with a measured result.

## Outcomes

### O1: When the operator asks, the trace analyst runs an experiment with score configs, scorers and prompts it made in OpenObserve, and answers with the scores
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/cluster-maintainer/internal/analyst/evals.go`, `new:deployments/applications/openobserve/evals/datasets/analyst_items.json`, `scripts/openobserve_mint_service_login.sh`, `scripts/openobserve_push_evals.sh`, `deployments/applications/secrets.tf`, `cli/tests/test_cluster_maintainer.py`, `applications/cluster-maintainer/README.md`, `.okf/components/openobserve.md`, `.okf/decisions/index.md`
- checked by: Go tests that the report run has no tool that writes, and on the prefix, the masking and number of items, the models and the limits on calls; after the deploy, one object of each kind made by the agent and one experiment open in OpenObserve with the scores the answer gave
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve v1.2.0 does not let a service account run an experiment over its API. Settled by spike:trace-analyst-evals/1: it can create, run, read and compare them.
- R2: OpenObserve's roles cannot keep the agent from changing the operator's evals. Settled by spike:trace-analyst-evals/2: they can, by granting single ids.
- R3: OpenObserve's roles cannot let the agent make saved prompts while they keep it from the operator's. Settled by spike:trace-analyst-evals/3: they can, with a prompt folder that root makes once.
