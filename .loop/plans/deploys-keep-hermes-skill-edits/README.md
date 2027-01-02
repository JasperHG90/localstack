---
type: plan
title: 'Plan: deploys-keep-hermes-skill-edits'
description: A deploy updates a skill Hermes has not changed and keeps the version of one it has changed.
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T20:26:13+00:00'
slug: deploys-keep-hermes-skill-edits
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# deploys-keep-hermes-skill-edits

Relayed from: none
## Intent

The repository ships 11 skills to Hermes in `deployments/applications/services/hermes/skills/`. The
first task of `deployments/applications/services/hermes.hcl` deletes `/opt/data/skills-library` and
writes them there again, and the start script deletes any skill of the same path in
`/opt/data/skills`. So every edit Hermes makes to one of these skills is gone after the next deploy.

The deploy will put them in `/opt/data/skills`, the folder Hermes may edit, and keep a copy of what it
last wrote in `/opt/data/shipped-skills`. For each skill it compares the two. The same, or no skill
there: the repository's version goes in. Different: Hermes changed it, so its version stays and the
deploy log names it. It worked when a deploy after an edit by Hermes leaves the edit in place, and a
deploy after an edit in the repository updates a skill Hermes did not touch.

Out of scope: the skills of `JasperHG90/skills`, which are another repository's, and merging an edit
by Hermes with one in the repository. A person does that.

## Problems

- P1: A deploy overwrites or deletes every edit Hermes made to a skill the repository ships.

## Goals

- G1: Hermes's edits to its skills survive deploys, and the repository can still update a skill Hermes left alone.

## Outcomes

### O1: A deploy keeps a shipped skill that Hermes changed, names it in its log, and updates one that Hermes did not change
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `cli/tests/test_hermes_on_macbook.py`
- checked by: tests that run the job's first task twice on one data folder, with an edit by Hermes, by the repository, by both, or a skill the repository dropped in between, and a test that the start script leaves the skills alone
- seen by: operator

### O2: The knowledge bundle says who owns a shipped skill and how an edit gets back to the repository
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/hermes.md`
- checked by: kmctl check, and a draft decision record for the operator to accept
- seen by: operator

## Could invalidate this plan

- R1: Hermes's `skills_sync.py`, which runs at each start, replaces or removes a skill of ours once it is in `/opt/data/skills`.
- R2: Hermes's curator archives or rewrites our skills once they are in `/opt/data/skills`, because it takes them for skills Hermes made.
