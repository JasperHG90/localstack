---
type: plan
title: 'Plan: ov-sync-consumer-readme'
description: Give applications/ov-sync-consumer a README with its purpose, how to build and test it, and Mermaid C4 Context and Container diagrams.
slug: ov-sync-consumer-readme
epic: null
depends_on: []
priority: null
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-05T19:45:33+00:00'
---

# ov-sync-consumer-readme

Relayed from: none

## Intent

`applications/ov-sync-consumer/` holds a Go module (`main.go`, `internal/`,
`Dockerfile`, `justfile`) and no README, so someone opening the folder gets
no orientation. This ticket adds
`new:applications/ov-sync-consumer/README.md` with:

1. What the binary does in a few sentences, and its two subcommands,
   `receiver` and `consumer`.
2. How to test and release it: the `justfile` recipes (`test`, `test-one`,
   `build`, `push`, `release`, `golden`, `anonymize`) and the image tag rule.
3. Where it is deployed and configured: the receiver task in
   `deployments/infrastructure/services/seaweedfs.hcl`, the consumer in
   `deployments/applications/services/ov-sync-consumer.hcl`, the prefix map.
4. Its architecture as Mermaid C4 diagrams drawn with the operator's
   `c4-diagrams` skill (JasperHG90/skills,
   `skills/architecture/c4-diagrams`): a System Context diagram and a
   Container diagram, each with a title, typed and described elements,
   labelled arrows with protocols, and a legend caption, checked against the
   skill's review checklist.

The design itself stays in `.okf/components/ov-sync-consumer.md` and ADRs
0026 and 0039. The README links to them and does not repeat them.

Outcome: the README exists, every path, recipe, subject and port it names
exists in the repository, and both diagrams pass the skill's review
checklist and parse as Mermaid.

## Problems

- P1: applications/ov-sync-consumer has no README, so its purpose, recipes and architecture are not visible where the code is.

## Goals

- G1: A reader opening the module folder learns what it is, how to work on it, and how its parts connect.

## Outcomes

### O1: The module folder has a README with C4 Context and Container diagrams
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:applications/ov-sync-consumer/README.md`
- checked by: the README's mermaid blocks parse with mermaid-cli, and a reviewer checks every name against the code and each diagram against the c4-diagrams review checklist
- seen by: operator

## Could invalidate this plan

- none
