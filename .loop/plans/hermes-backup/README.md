---
type: plan
title: 'Plan: hermes-backup'
description: "Hermes's data on the MacBook has an encrypted copy outside the Mac, and a restore was tried."
slug: hermes-backup
schema_version: '2.0'
status: draft
epic: hermes-macbook
depends_on: []
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T17:54:34+00:00'
---

# hermes-backup

Relayed from: none

## Intent

The operator wants a backup of Hermes later (2026-12-31).

`/opt/data` on the MacBook holds its memory, chats, skills and scheduled jobs, about 11 GB. Nothing copies it off the
Mac: the backups to Google Cloud Storage leave Hermes out, and Time Machine has no disk. The old copy on radxa is from
before the move.

`hermes backup` makes one zip, and `hermes import` restores it. The zip also holds keys and logins, so it has to be
encrypted before it leaves the Mac, with a key that is not only on the Mac.

The operator still has to say where the copy goes: Google Cloud Storage, a disk at home, or both.

It works when a copy made at night was restored elsewhere and holds the same number of chats and jobs, and when a
missed backup raises an alert.

## Problems

- P1: Hermes's memory, chats and jobs are gone when the Mac's disk fails.

## Goals

- G1: The operator can get Hermes back after the Mac is lost.

## Outcomes

### O1: A nightly encrypted copy exists outside the Mac, and restores
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `bootstrap/roles/macos_hermes/tasks/main.yml`
- checked by: a restore of the newest copy
- seen by: operator

## Could invalidate this plan

none
