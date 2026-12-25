---
type: plan
title: 'Plan: lab-mcp-ops'
description: A second MCP server with narrow write tools (restart an alloc, dispatch a job) on its own Vault role, behind the same Bifrost MCP gateway.
slug: lab-mcp-ops
schema_version: '2.0'
status: draft
epic: lab-mcp
depends_on:
- lab-mcp-read
priority: null
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:05:48+00:00'
---

# lab-mcp-ops

Relayed from: none

## Intent

Some agents may act on the cluster, but only through a short list of
operational verbs: restart an allocation, dispatch a parameterized job, and
similar actions that change no Terraform-managed config. These live in a
separate server and Nomad job from `lab-mcp-read`, with its own Vault JWT role
(ADR 0006) whose Nomad policy grants only those capabilities. Bifrost exposes
it beside the read server, and only virtual keys that name its tools can call
them. No tool runs `terraform`, `nomad job run`, or writes Vault policy:
config changes keep going through the two Terraform roots.

Each new verb is its own decision: which Nomad capability it needs and why
no read covers it.

Outcome: a key granted `restart_alloc` restarts a named allocation and Nomad's
event stream shows it; a key without it does not see the tool; the server's
Vault token is refused `submit-job`.

## Problems

- P1: An agent that finds a stuck allocation through `lab-mcp-read` cannot act on it without a human.

## Goals

- G1: Named agents run a fixed set of operational actions through MCP, each capped by a Nomad policy that grants nothing else.

## Outcomes

### O1: A granted key restarts an allocation and the server's token cannot submit a job
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/infrastructure/machine_roles.tf`
- checked by: a restart through Bifrost and a denied submit-job with the server's token
- seen by: operator

## Could invalidate this plan

- Nomad's ACL capabilities may not separate restart from broader job writes
  (`alloc-lifecycle` versus `submit-job`) finely enough for the verbs wanted.
  Then the Vault cap is wider than the tool list suggests.
