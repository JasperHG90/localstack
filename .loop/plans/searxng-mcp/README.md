---
type: plan
title: 'Plan: searxng-mcp'
description: Self-host SearXNG and an MCP server in front of it, served through Bifrost's MCP gateway so Hermes and Claude Code get web search with no search API key.
slug: searxng-mcp
schema_version: '2.0'
status: draft
epic: lab-mcp
depends_on: []
priority: null
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:19:27+00:00'
---

# searxng-mcp

Relayed from: none

## Intent

Agents get web search without a paid search API. A SearXNG job (JSON output
on, no public UI) and an MCP server in front of it (`mcp-searxng` over
streamable HTTP, or the relay variant with bearer auth and SSRF-guarded URL
reads) run as Nomad jobs in `deployments/applications/services.tf`, on an
arm64 worker with room (not radxa, which is short of memory). Bifrost
(`deployments/applications/services/bifrost.hcl`) registers the MCP server,
and the virtual keys for Hermes and the laptop get its tools. Hermes drops to
this instead of any built-in search it carries.

This is the first real tool behind Bifrost's MCP gateway, so it tests the
per-key tool filtering that `lab-mcp-read` relies on, with a tool that holds
no cluster credential.

Outcome: with the Hermes key, an MCP client lists the search tools at
Bifrost's `/mcp` and a search returns results; a key without them lists no
search tools; SearXNG is not reachable from outside the cluster network.

## Problems

- P1: Agents on the cluster have no self-hosted web search, so they either cannot search or depend on a third-party search API.

## Goals

- G1: Hermes and Claude Code search the web through a SearXNG tool that Bifrost grants per virtual key.

## Outcomes

### O1: A granted key searches the web through Bifrost's /mcp
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/applications/services/bifrost.hcl`
- checked by: an MCP client running one search with a granted and an ungranted key
- seen by: calling code

## Could invalidate this plan

- Bifrost 2.7.0 may not filter MCP tools per virtual key or serve `/mcp` to
  outside clients; this shares risk 1 of `lab-mcp-read`, and one spike
  answers both.
- Upstream engines (Google, Bing, DuckDuckGo) rate-limit or block a single
  home IP quickly, which would leave search too unreliable to be worth a job.
