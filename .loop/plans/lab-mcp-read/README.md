---
type: plan
title: 'Plan: lab-mcp-read'
description: A read-only MCP server for the cluster, hosted as a Nomad job behind Bifrost's MCP gateway, with one virtual key per agent choosing its tools.
slug: lab-mcp-read
schema_version: '2.0'
status: draft
epic: lab-mcp
depends_on: []
priority: null
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:05:45+00:00'
---

# lab-mcp-read

Relayed from: none

## Intent

Agents (Claude Code on a laptop, Hermes, CI) can read cluster state through
MCP tools instead of shelling out to `localstack`. A new app under
`applications/lab-mcp` serves the reads the CLI's `cli/src/localstack_cli/api/`
layer already does (status, services, alloc health, alloc logs) over
streamable HTTP. It runs as a Nomad job with its own Vault JWT role
(ADR 0006) whose Nomad and Consul policies only read. Bifrost 2.7.0
(`deployments/applications/services/bifrost.hcl`) registers it as an MCP
client and serves its tools at `/mcp`. Each agent gets a
`bifrost_virtual_key` in `deployments/applications/services.tf` whose MCP
config lists its tools; a key with no MCP config sees none.

Vault caps the worst case (the server's role only reads), and Bifrost does
the per-agent split. The server holds no write grant, so invariant I5 stays
true in spirit and `cli/tests/test_read_guardrails.py` keeps holding for the
shared code. Record the choice with a decision record (privileges set per
server tier in Vault, per agent in Bifrost; virtual keys are static bearer
secrets, an accepted exception to ADR 0005).

Outcome: with an agent's virtual key, an MCP client lists only that key's
tools at Bifrost's `/mcp` and a `status` call returns the same jobs
`localstack status` shows; a key without MCP config lists no tools; a second
`terraform plan` shows no change.

## Problems

- P1: Agents can only read cluster state by running the `localstack` CLI with a human's session, which Hermes and CI do not have.

## Goals

- G1: Agents read cluster state through MCP tools gated per agent by a Bifrost virtual key, from a server whose Vault role only reads.

## Outcomes

### O1: An agent's virtual key lists and calls only its read tools at Bifrost's /mcp
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/applications/services/bifrost.hcl`, `deployments/infrastructure/machine_roles.tf`
- checked by: an MCP client listing tools with two keys and calling status
- seen by: calling code

## Could invalidate this plan

- Bifrost 2.7.0 may not filter MCP tools per virtual key, or may not serve
  its `/mcp` to outside MCP clients (only inject tools into inference). Then
  the per-agent split has nowhere to live.
- The `bifrost` Terraform provider may not set a virtual key's MCP config,
  leaving keys made by hand like `Leo` and `jasper-laptop-cc`.
- Reusing `cli/src/localstack_cli/api/` from a server may need a token
  source other than the CLI session; if the api layer is bound to the
  session, the server needs its own fetch layer.
