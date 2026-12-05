---
type: plan
title: 'Plan: onboard-workflow-how-to'
description: A how-to for an agent working in another repository that wants one of its GitHub workflows onboarded to the lab.
slug: onboard-workflow-how-to
epic: null
depends_on: []
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-05T08:16:26+00:00'
---

# onboard-workflow-how-to

Relayed from: none

## Intent

An agent working in `JasperHG90/kmctl` needed lab access for a workflow and
had to work out alone what to ask for. The `onboard-repo` skill in
`.claude/skills/onboard-repo/SKILL.md` serves an agent inside this
repository, and the how-tos
`docs/how-to/authenticate-a-github-workflow-to-the-lab.md` and
`docs/how-to/sync-repository-folders-to-the-ov-sync-bucket.md` tell the
operator to edit this repository's Terraform. An agent in another repository
can do neither.

This ticket adds
`new:docs/how-to/request-lab-access-for-a-workflow-in-another-repository.md`,
for that agent: choose the workflow file name, send the operator the four
inputs `onboard-repo` asks for (repo, workflow, sync docs, folders), get back
the role key and a localstack commit SHA, write the caller workflow, and read
the first run's errors. The two existing how-tos link to it.

Outcome: the page passes `cli/tests/test_how_to_skeleton.py` and
`kmctl check`, and every path, input and error string it names exists in
this repository.

## Problems

- P1: An agent in another repository has no page saying how to get a workflow onboarded to the lab.

## Goals

- G1: The next repository's agent asks the operator for the right thing the first time.

## Outcomes

### O1: A how-to tells an agent in another repository how to get a workflow onboarded
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:docs/how-to/request-lab-access-for-a-workflow-in-another-repository.md`, `docs/how-to/authenticate-a-github-workflow-to-the-lab.md`, `docs/how-to/sync-repository-folders-to-the-ov-sync-bucket.md`
- checked by: `uv run --directory cli pytest tests/test_how_to_skeleton.py -q` and `kmctl check`
- seen by: operator

## Could invalidate this plan

- none
