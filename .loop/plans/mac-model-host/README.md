---
type: plan
title: 'Plan: mac-model-host'
description: Serve a local model from a 36 GB Apple Silicon MacBook on the LAN and add it to Bifrost as a custom provider, outside Nomad.
slug: mac-model-host
schema_version: '2.0'
status: draft
epic: null
depends_on: []
priority: null
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:19:32+00:00'
---

# mac-model-host

Relayed from: none

## Intent

The lab gets its first local LLM. A 36 GB M3 MacBook serves one model with
Metal through an OpenAI-compatible server (`llama-server` from llama.cpp or
`mlx_lm.server`, picked by a spike on tokens per second and memory) started
by launchd, with an API key and sleep turned off. It stays outside Nomad:
containers on macOS cannot use the GPU. Bifrost adds it as a custom provider
next to `embark` in `deployments/applications/services/bifrost.hcl`, with
the key in Vault, and the router's classifier (`clef:27b`, 3 s timeout) is
the first candidate to move onto it. The Mac gets a page under `.okf/nodes/`
and a row in `.okf/nodes/placement.md`.

Outcome: a chat call with a Bifrost key naming the Mac's model returns a
reply generated on the Mac; the Mac's server refuses a call without its key;
the Mac serves after a reboot with the lid closed.

## Problems

- P1: Every chat model the lab uses runs at a cloud provider, so private data leaves the house and each call costs quota.

## Goals

- G1: Bifrost routes chosen calls to a model served on the MacBook on the LAN.

## Outcomes

### O1: A Bifrost call to the Mac's model returns a locally generated reply
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services/bifrost.hcl`, `deployments/applications/services.tf`, `.okf/nodes/placement.md`
- checked by: one chat call through Bifrost and one refused call without the server key
- seen by: calling code

## Could invalidate this plan

- macOS caps GPU-wired memory below the 36 GB total by default; if the
  model worth running plus its context does not fit under the cap (or a
  raised `iogpu.wired_limit_mb`), the Mac is too small for the job.
- A laptop with the lid closed may sleep or throttle whatever `pmset` says,
  which would make it an unreliable provider.
