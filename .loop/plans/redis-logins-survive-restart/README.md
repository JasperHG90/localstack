---
type: plan
title: 'Plan: redis-logins-survive-restart'
description: Redis saves the logins that Vault makes, so a restart of Redis no longer locks its callers out.
tags:
- plan
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T03:53:14+00:00'
slug: redis-logins-survive-restart
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# redis-logins-survive-restart

Relayed from: none

## Intent

Vault makes embark a Redis login that Redis keeps in memory only. After the power-off
of 2026-12-26, embark got its login at 18:18 UTC, Redis started again at 18:24 with an
empty list, and embark ran without its cache for the rest of the day. Vault renewed the
lease all along, and would have for 30 days, because a renewal does not make the login
again.

Vault's Redis plugin has no setting that saves a login. So the task's start script
gives Redis an ACL file on a host volume and saves the logins within seconds of a
change. At a start it writes the `default` user from the admin password in Vault and
keeps the others. The file holds hashes, never a password.

It works when a killed Redis comes back and embark's login still does.

## Problems

- P1: Any restart of Redis deletes every login that Vault made, and nothing makes them again for up to 30 days.

## Goals

- G1: Callers keep their Redis cache through a restart of Redis or of its node, without anyone restarting them.

## Outcomes

### O1: A login that Vault made still works after Redis is killed and starts again
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/infrastructure/services/redis.hcl`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/database.tf`, `new:cli/tests/test_redis_logins.py`, `.okf/components/redis.md`, `.okf/components/vault-secrets-engines.md`, `.okf/components/embark.md`
- checked by: a test that kills a real Redis started by the job's own script, and a kill of the live one
- seen by: operator

## Could invalidate this plan

- Redis or Vault does not work with a saved login file: the login is lost in a hard kill, a changed admin password is ignored, or a revoked login comes back. Settled by spike:redis-logins-survive-restart/1.
