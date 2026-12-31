---
type: plan
title: 'Plan: loop-judgements-dataset'
description: "Every judgement a loop harness asks through agentgateway lands in an OpenObserve dataset of its own within minutes."
slug: loop-judgements-dataset
tags:
- plan
epic: null
depends_on: []
priority: null
schema_version: '2.0'
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:55:28+00:00'
---

# loop-judgements-dataset

Relayed from: none

## Intent

The loop harness asks a decision model small questions, such as whether a plan should be split.
The operator wants those questions and answers in an OpenObserve dataset that fills itself, like
`viking_search_calls` does.

The operator chose the gateway's traces as the source, not the loop's ledger. So a repository's
judgements count only when its `.loop/config.toml` points at agentgateway. This repository's
config changes for that through the `config_update` tool, outside this ticket's commit.

`feed.py` gets a third query and a third dataset, `loop_judgements`. Other callers ask decision
models too: llm-guard and OpenObserve's own scorers. A loop call is told apart by its question's
name, not by its model or caller. loopctl 4.1.0 sends each question under its stable id:
`review.again`, `review.repeat`, `review.hides-defect`, `review.reviewers`, `ask.route` or
`plan.split` (`judge.py` and `points.py` in the installed package). The extra question
`review.hides-defect-quote` decides nothing and gets no item.

One item per judgement: the state and the question as input, the model's answer as output, and the
id, the model and the caller as tags or metadata. The answer is the model's guess, so an item is
labeled only once a person corrected it. The ledger's labels stay out: a span holds no judgement
id to join them on. A call with no answer, such as a 401, gets no item.

The query matches the path and the name in the answer: `url_path LIKE '%/systemone'` with
`strpos(gen_ai_output_messages, '\"plan.split\":') > 0`, one `strpos` per name, backslash included
(spike:loop-judgements-dataset/1). Three traps from that spike. OpenObserve stores the operation of
these calls as `chat`, so `gen_ai_operation_name` does not find them. A name in the input also
matches llm-guard calls that quote one. `gateway_masked` should stay `false` for a decision call, so a
judgement whose text holds `<masked>` is left out by that text.

It works when a judgement asked through the gateway shows in `loop_judgements` within two periods
of the feeder, once, and no llm-guard or scorer call does.

## Problems

- P1: Loop judgements reach no OpenObserve dataset, so nobody can review them or run experiments on them there.

## Goals

- G1: Loop judgements collect in one dataset without anyone running anything.

## Outcomes

### O1: Each loop judgement asked through agentgateway becomes one item in dataset loop_judgements
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/openobserve-dataset-feeder/feed.py`, `deployments/applications/services/openobserve-dataset-feeder.hcl`, `new:deployments/applications/openobserve/evals/datasets/loop_judgements.json`, `deployments/applications/services.tf`, `deployments/applications/secrets.tf`, `cli/tests/test_openobserve_dataset_feeder.py`
- checked by: tests that feed loop, llm-guard and scorer calls, a repeated run and a call without an answer; after the apply, one real judgement found in the dataset
- seen by: operator

### O2: The knowledge bundle, the evals README and the gateway reference describe the dataset and how a repository joins it
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/openobserve.md`, `deployments/applications/openobserve/evals/README.md`, `docs/reference/llm-gateway.md`
- checked by: `kmctl check` and `just pre_commit`
- seen by: operator

## Could invalidate this plan

- R1: The span of a loop call does not hold the question names and the answers in a form a query can read. Settled by spike:loop-judgements-dataset/1: both are there, as JSON in a JSON string.
