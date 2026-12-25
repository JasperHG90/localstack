---
type: plan
title: 'Plan: ov-sync-consumer-v0-2-2'
description: Ship the ov-sync consumer's change logging by moving both roots to image v0.2.2.
tags:
- plan
generated:
  by: process:loopctl/2.5.2.dev2+g72ca47a90
  at: '2026-12-02T15:18:36+00:00'
slug: ov-sync-consumer-v0-2-2
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# ov-sync-consumer-v0-2-2

Relayed from: none

## Intent

The change logging landed in ov-sync-consumer-log-sends is in the source but
not in the running image. Both Terraform roots name image `v0.2.1`: the
consumer job in `deployments/applications/services.tf` and the receiver
sidecar of the seaweedfs job in `deployments/infrastructure/services.tf`.
They move to `v0.2.2`, which the operator builds and pushes before the
apply. It worked when both roots name `v0.2.2`, no file names `v0.2.1`, and
each root's plan changes only the job that carries the image.

## Problems

- P1: both roots still run image v0.2.1, which logs no OpenViking changes.

## Goals

- G1: both roots name image v0.2.2 and change nothing else.

## Outcomes

### O1: Both roots name image v0.2.2
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/infrastructure/services.tf`
- checked by: a grep that finds v0.2.2 twice and v0.2.1 nowhere under deployments/, and a terraform plan of each root
- seen by: operator

## Could invalidate this plan

- none
