---
type: plan
title: 'Plan: hermes-a2a-bifrost'
description: Expose Hermes as an A2A agent and register it in Bifrost's Agent Gateway, so an agent off the cluster can send Hermes tasks with a virtual key.
slug: hermes-a2a-bifrost
schema_version: '2.0'
status: draft
epic: lab-mcp
depends_on: []
priority: null
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:05:51+00:00'
---

# hermes-a2a-bifrost

Relayed from: none

## Intent

Hermes runs the `v0.23.4` upstream image (`applications/hermes/Dockerfile`),
and upstream shipped A2A v1.0 in v0.20.0, so the image should already carry
it. Turn on Hermes's A2A server in its config
(`deployments/applications/services/hermes.hcl`), register its agent card in
Bifrost's Agent Gateway (`deployments/applications/services/bifrost.hcl`),
and grant a virtual key in `deployments/applications/services.tf` access to
it. The running gateway, the open-source `maximhq/bifrost` image at 2.7.0,
already shows Agents > Agent Catalog in its admin UI, where an agent's card,
upstream auth and allowed virtual keys are set (operator's screenshot,
2026-12-08), so no upgrade or Enterprise build is needed. An agent off the
cluster, such as Claude Code on the operator's laptop, then sends Hermes a task through Bifrost and gets the result back. Bifrost
holds the per-agent grant, and Hermes's own A2A auth only accepts Bifrost.

Outcome: with a granted key, fetching the agent card from Bifrost returns
Hermes's card rewritten to Bifrost's address, and a task sent through it
returns a Hermes reply; a key without the grant is refused.

## Problems

- P1: An agent off the cluster cannot hand Hermes a task; the only ways in are Telegram and the Hermes CLI inside the job.

## Goals

- G1: An agent with a granted Bifrost virtual key sends Hermes an A2A task through Bifrost and gets its reply.

## Outcomes

### O1: A task sent to Hermes through Bifrost's Agent Gateway returns a reply for a granted key only
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/hermes.hcl`, `deployments/applications/services/bifrost.hcl`, `deployments/applications/services.tf`
- checked by: an A2A client sending one task with a granted and an ungranted key
- seen by: operator

## Could invalidate this plan

- Claude Code has no A2A client of its own. Calling Hermes from a laptop
  session may need an MCP tool that wraps A2A, or Bifrost exposing agents
  as MCP tools; without one the laptop half of the intent fails.
- Hermes's A2A server may only serve its built-in skills, not a full agent
  turn with memory and tools, which would make it a narrow tool rather than
  the agent.
