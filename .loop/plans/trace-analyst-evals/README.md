---
type: plan
title: 'Plan: trace-analyst-evals'
description: "The trace analyst writes its own evaluations in OpenObserve and runs experiments with them to test an improvement."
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

**What it can make.** The operator asked for the full set: score configs, scorers, eval jobs, saved
prompts for the playground, dataset items and experiments.

An eval job is the one that keeps costing after the agent is done, because it scores new spans until
someone stops it. So code checks each job before it is sent: an operator from the list
`scripts/openobserve_push_evals.sh` allows, since OpenObserve scores every span on an unknown one, a
filter that is not empty, and a sampling rate under a limit. Each report lists its active jobs.

**Three job slots, one prompt folder.** A job the agent makes itself cannot be started until root
grants its id (spike:trace-analyst-evals/3). So the apply makes three draft jobs, `analyst_job_1` to
`analyst_job_3`, and grants each to the agent, which rewrites, starts and pauses them. Three is also
the most it can run at once. Prompts go in one folder, where the grant covers new ones too. The
push activates every job in git that is not active, so the slots are not files in
`openobserve/evals/eval_jobs/`. The setup that makes them never touches one that exists.

The role still allows a sampling rate of 1.0, `archive`, after which a slot cannot be started again,
and `manual_eval`, which for a span that does not exist made the server retry about 80 times a second
until a restart. The agent's code never calls those two and caps the rate. A saved prompt changes no agent: the lab's agents
read their prompts from git.

**Where the evals are stored.** In OpenObserve, not in git. The files in
`deployments/applications/openobserve/evals/` stay the operator's. The agent's score configs,
scorers, eval jobs, prompts and experiments carry the prefix `analyst_`. `scripts/openobserve_push_evals.sh` never deletes
an object without a file, so an apply leaves them alone. An eval worth keeping is one the operator
copies into git. A pull request for that is part of the deferred work.

**One dataset, made up front.** The dataset `analyst_items` is a file in git like the others,
because OpenObserve lets a login add items only to a dataset granted to it by id
(spike:trace-analyst-evals/2). The agent fills it, tags the items of each experiment, and picks them
with the experiment's `datasetFilter`. The same rule means the agent cannot change a scorer it made,
so a changed scorer is a new one under a new name.

**What its login may do.** It gets 403 on every change to the operator's evals, as long as the role
never holds `AllowPut` or `AllowDelete` on `_all_default`. It can read the operator's scorers and use
them. The role does not know the prefix, so only code holds that. The grants and the API routes are
in spike:trace-analyst-evals/1. `scripts/openobserve_mint_service_login.sh` finds a dataset by name but
not a provider, so it learns that too.

The agent runs an experiment and reports the result with the number of items. It changes no
agent, prompt or model in use. Code limits how many model calls one experiment and one day may
make, with the count that `POST /experiments/preview` gives before anything runs. OpenObserve's own
retries are not in that count.

It works when a report names an experiment the agent chose, with both scores, and the operator can
open its dataset, scorer and run in OpenObserve.

## Problems

- P1: The agent can say that something goes wrong, but cannot measure it or test whether a change would help.

## Goals

- G1: Proposals to improve an agent come with a measured result.

## Outcomes

### O1: The trace analyst makes score configs, scorers, eval jobs and prompts in OpenObserve, runs experiments with them and reports the scores
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/openobserve/evals/datasets/analyst_items.json`, `scripts/openobserve_mint_service_login.sh`, `deployments/applications/secrets.tf`, `deployments/applications/variables.tf`, `applications/cluster-maintainer/README.md`, `.okf/components/openobserve.md`
- checked by: Go tests on the prefix, the eval job checks and the limits; after the deploy, one object of each kind made by the agent, and one experiment the agent started, open in OpenObserve with the scores the report gives
- seen by: operator

## Could invalidate this plan

- R1: OpenObserve v1.2.0 does not let a service account run an experiment over its API. Settled by spike:trace-analyst-evals/1: it can create, run, read and compare them.
- R2: OpenObserve's roles cannot keep the agent from changing the operator's evals. Settled by spike:trace-analyst-evals/2: they can, by granting single ids.
- R3: OpenObserve's roles cannot let the agent start and stop its own eval jobs and make saved prompts while they keep it from the operator's. Settled by spike:trace-analyst-evals/3: they can, with job slots and a prompt folder that root makes once.
