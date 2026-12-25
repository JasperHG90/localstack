---
type: verdict
title: 'Verdict: mlflow-tracing plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of mlflow-tracing: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-29T19:57:30+00:00'
slug: mlflow-tracing
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds: the three spikes settle R1 and R2 well, and nothing in the
repo contradicts the Postgres, SeaweedFS, backup or OIDC choices. The plan
fails on three gaps that could break it as written: O1 can ship alone as an
open MLflow (p1), the plugin's user and token store is ephemeral by default
(p2), and no node is named or shown to have room (p3, a spike question).

## Checked

- Spike 1: README outcome, stdout (20 PASS lines, live discovery of both Vault
  issuers, lab advertises no `profile`), stderr and run.json (exit 0). The
  evidence answers R1 for issuer selection, groups from the id_token and the
  opaque access token. A live login stays untested, which the plan says and
  eval r5 covers.
- Spikes 2 and 3: unauthenticated POST /v1/traces gets 401 under basic-auth
  and under the plugin; only /health is open, which matches the Nomad check
  in eval r1. R2 is settled.
- Old jobspec at fab7e538^: host networking, static port 5050, radxa
  constraint, 768 MB, pip install at start, no auth.
- `deployments/applications/database.tf` (roles and databases maps, the
  openviking pattern exists), `storage.tf` (bucket catalog and the
  `seaweedfs_durable_buckets` list feeding the restore policy),
  `deployments/infrastructure/services/backup-s3.hcl` (one rclone line per
  durable bucket). The plan's touches cover these.
- The plugin source from the spike's uv cache: `config.py` defaults for
  OIDC_USERS_DB_URI and SECRET_KEY.
- Node memory in `.okf/nodes/placement.md` and the per-node pages. Live
  `nomad node status` was refused (403), so p3 needs a spike.
- Problems, Goals and Outcomes against the prose: they match apart from p1.

## Findings

- p1: O1 is listed as a standalone behaviour, but shipping it alone reopens
  the bypass P2 names. plan.split acts on that fact.
- p2: the plugin's own store defaults to SQLite in the container and SECRET_KEY
  to a random value, so access tokens, users and sessions are lost on every
  restart. The plan has no decision on where they live.
- p3: no node is named, and the recorded figures leave no clear home for 768 MB.
  A spike should measure free and unreserved memory per node.

## Notes

Smaller things the build will settle: the OIDC client's redirect URI must be
the plugin's `/callback` on the https host behind HAProxy, and the plugin's
default permission decides whether a new user can write traces to an
experiment.
