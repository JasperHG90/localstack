---
type: verdict
title: 'Verdict: openobserve-watcher plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of openobserve-watcher: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-10T05:40:06+00:00'
slug: openobserve-watcher
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. R1 is settled by spike openobserve-watcher/1, and the Vault, provider and network claims check out against the repo. One fact is wrong: the plan puts the state host volume in the applications root, which goes against the documented root boundary. Because of that, the outcomes' `touches` leave out files that must change. Fix the placement and the plan can go ahead.

## Checked

- R1 against spike 1. `files/r1.sh` SSHes to 192.168.2.46 and curls api.telegram.org, which returned HTTP 302 over TLS. It also queries Prometheus for jetson-orin-nano, which showed 1155 MB and 5368 MHz unallocated. That answers the risk.
- The Vault path rule. `bootstrap/roles/nomad_server/templates/vault_nomad_workloads.hcl.j2` grants read on `secret/data/<ns>/<nomad_job_id>/*`. acme is not a precedent here, because it uses its own JWT role (`vault_jwt_auth_backend_role.acme`). backup-postgres is one: it is a periodic job with `vault {}` that reads `default/backup-postgres/*`. So a periodic child reading its parent's path is already proven.
- The provider. `deployments/applications/.terraform.lock.hcl` pins vault 5.3.0. The 5.3.0 binary contains `data_json_wo` and `data_json_wo_version`. Terraform is 1.16.5, and `ephemeral "vault_kv_secret_v2"` with `.data` is already used in `applications/providers.tf` and `services.tf`. The operator's token reads `secret/data/default/*` (`infrastructure/identity.tf:479`).
- The bot token. `default/grafana/telegram` carries `bot_token` (`grafana.hcl:354`), and `var.telegram_alert_chat_id` exists in `applications/variables.tf`.
- The health check. OpenObserve serves `/healthz` on 5080 (`openobserve.hcl:113`), and ufw admits 192.168.2.46 on 5080 (`applications/services.tf:64`).
- The deployer's Nomad `deploy` policy has the `host-volume-*` and `mount-readwrite` capabilities, so the volume would apply from either root. The objection in p1 is about the boundary, not permissions.
- The 2.0 facts. One problem, one goal, O1 as a behaviour and O2 as support that needs O1. They match the prose, apart from the touches gap in p1.

## Findings

- p1: the plan puts the host volume in the wrong root. `.okf/architecture/deployment-layers.md` says all host volumes live in `deployments/infrastructure/services.tf` under `### Dynamic Host Volumes`, and that the applications root holds none. The plan creates `openobserve_watcher_state` in `deployments/applications/services.tf` and does not say it is departing from that rule. Moving the volume puts `deployments/infrastructure/services.tf`, `.okf/components/host-volumes.md` and the deployment-layers volume count into scope, and the infrastructure root must be applied first. None of these are in O1 or O2 `touches`, so plan.split would act on the wrong facts. Keeping it in applications instead is a choice about how the roots are split, which needs a stated reason and a record.

## Notes

This is for the builder, not a finding. curlimages/curl runs as a non-root user (curl_user). The `mkdir` volumes in this repo are written by tasks that set `user = "root"` (grafana, loki, tempo, nats, prometheus, embark). If the state file cannot be written, the job sends a down message on every run, because it writes state only after a successful send. The stopped-OpenObserve check in O1 would catch that.
