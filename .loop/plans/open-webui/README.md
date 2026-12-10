---
type: plan
title: 'Plan: open-webui'
description: Run Open WebUI as the household chat app, signing in through Vault's OIDC provider and using Bifrost for models and MCP tools.
slug: open-webui
schema_version: '2.0'
status: draft
epic: null
depends_on: []
priority: null
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T15:19:30+00:00'
---

# open-webui

Relayed from: none

## Intent

People with Vault accounts get one chat app for the lab's models. Open WebUI
runs as a Nomad job (arm64 image) in `deployments/applications/services.tf`
with its state in Postgres, signs people in through Vault's OIDC provider (a
new client in `deployments/infrastructure/oidc.tf`, callback
`/oauth/oidc/callback`, local sign-up off), and reaches models through one
Bifrost virtual key. Tools come from Bifrost's MCP gateway over streamable
HTTP, so it gets web search once `searxng-mcp` lands. The edge serves it on a
lab name through `deployments/infrastructure/services/haproxy.hcl`.

Outcome: a Vault user signs in at the lab name, picks a Bifrost model and
gets a reply; a person without a Vault account cannot sign in or sign up; a
second `terraform plan` of both roots shows no change.

## Problems

- P1: The household has no chat app on the lab's models; only Hermes over Telegram and the operator's own tools reach them.

## Goals

- G1: Vault users chat with the lab's models in a web app that signs them in through Vault and holds no provider key of its own.

## Outcomes

### O1: A Vault user signs in and chats with a Bifrost model
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/infrastructure/oidc.tf`, `deployments/infrastructure/services/haproxy.hcl`
- checked by: a sign-in and one chat as a Vault user, and a refused sign-up
- seen by: operator

## Could invalidate this plan

- No arm64 worker may have the memory Open WebUI needs; radxa is already
  short, and firebat carries the control plane. Then it has no home.
- Open WebUI with one shared Bifrost key gives every user the same model
  budget and logs one caller; if per-person keys are needed, the design
  changes.
