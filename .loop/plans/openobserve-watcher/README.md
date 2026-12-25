---
type: plan
title: 'Plan: openobserve-watcher'
description: A Nomad periodic job on jetson-orin-nano checks OpenObserve's health every five minutes and posts to Telegram when it goes down or comes back, so alerts do not stop silently once Grafana is gone.
slug: openobserve-watcher
status: draft
epic: grafana-to-openobserve
depends_on: [openobserve-alerts]
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T18:53:46+00:00'
---

# openobserve-watcher

Relayed from: none

## Intent

Once `grafana-loki-removal` runs, OpenObserve sends every alert. If
OpenObserve dies, nothing says so, because its own alerts die with it. This
ticket adds a Nomad periodic batch job, `openobserve-watcher`, in the
applications root. Every five minutes it curls
`http://192.168.2.29:5080/healthz` and posts to the same Telegram chat
through OrangeClusterAlertBot when the result changes: one message when
OpenObserve goes down, one when it comes back. It catches a dead OpenObserve,
not a whole-lab outage: with firebat down there is no Nomad server to launch
it. `grafana-loki-removal` waits for it, because Grafana covers this until
then.

The outcome that shows it worked: stopping OpenObserve's allocation across
one check produces exactly one `[watcher] OpenObserve is down` message,
later checks while it stays down send nothing, and starting it again sends
one `[watcher] OpenObserve is back` message.

### Choices

- **Node: jetson-orin-nano, not ubuntu.** The operator first chose ubuntu.
  spike:openobserve-infra-views/10 measured ubuntu at 136 MB unallocated on
  2026-12-09, and the 128 MB Hosts collector leaves it 8 MB, too little for
  even a small task. firebat has memory (9243 MB) but its CPU is fully
  reserved and `.okf/nodes/firebat.md` says new jobs go elsewhere.
  orangepi4a runs OpenObserve, so a watcher there dies with it. radxa has
  534 MB before the collector and already holds most jobs. jetson has
  1283 MB before the collector (about 1155 MB after) and runs only embark.
  The job asks for 50 MHz and 32 MB.
- **Message on change, with a state file.** Each periodic child gets a fresh
  alloc dir, so state needs a host volume (`acme_lego_state` does the same
  for the periodic `acme` job; only its volume is a precedent here, not its
  Vault role). Every host volume is in the infrastructure root
  (`.okf/architecture/deployment-layers.md`), so a
  `nomad_dynamic_host_volume` `openobserve_watcher_state` (plugin `mkdir`,
  pinned to jetson) goes in `deployments/infrastructure/services.tf` under
  `### Dynamic Host Volumes`, and the infrastructure root is applied before
  the applications root, or the job cannot be placed. The volume holds one
  file with `up` or `down`. A missing file reads as `up`. The job writes
  the new state only after Telegram answers with success, so a failed send
  is retried on the next run instead of lost. curlimages/curl runs as a
  non-root user and a `mkdir` volume is owned by root, so the task sets
  `user = "root"` to write it.
  Tradeoff: one extra resource and about 20 lines of shell, against the
  stateless choice of one message per failed run, which floods 12 messages
  an hour at a five-minute period or delays the first alert by up to 30
  minutes at a 30-minute period. The cost of messaging on change: one
  missed message is never repeated, where OpenObserve's own critical
  alerts repeat after 30 minutes.
- **A check fails** when curl gets no 2xx within 10 seconds after two
  retries (`--retry 2`), so a single dropped packet does not page. An
  OpenObserve redeploy that spans a check sends a down and a back message.
  That is accepted noise.
- **Reaching api.telegram.org:** the task runs with `network_mode = "host"`
  and leaves through the node's own route, as Grafana on ubuntu and Hermes
  on radxa already do. No proxy and no firewall rule: ufw on the workers
  limits inbound traffic only, and 5080 on orangepi4a already admits
  192.168.2.46 (`deployments/applications/services.tf`, the Alloy rules).
  The image is a small multi-arch image with `sh`, `curl` and CA
  certificates (curlimages/curl), pinned by digest alone, as
  `cli/tests/test_jobspec_images.py` requires.
- **The bot token: Terraform copies it.** The nomad-workloads Vault role
  lets a job read only `secret/data/default/<job_id>/*`, so the job cannot
  read `default/grafana/telegram`. `deployments/applications/secrets.tf`
  gains a `vault_kv_secret_v2` at `default/openobserve-watcher/telegram`
  whose `data_json_wo` comes from an `ephemeral "vault_kv_secret_v2"` read
  of `default/grafana/telegram`. The token never enters state, and there
  stays one place the operator edits. The installed vault provider 5.3.0
  carries `data_json_wo_version`. Rotating the token means bumping
  `data_json_wo_version`, because Terraform cannot see an ephemeral value
  change. Periodic children read their parent's path, as the periodic
  `backup-postgres` job reads `default/backup-postgres/*` with `vault {}`. The chat id goes in through `templatefile` from
  `var.telegram_alert_chat_id`, which is not a secret.
- **The token never reaches argv.** A Nomad `template` renders a curl
  config file under `secrets/` holding the `sendMessage` URL, and curl reads
  it with `-K`, as `scripts/openobserve_push_alerts.sh` does with the root
  login.

When `grafana-loki-removal` moves the bot token off `default/grafana/`, it
changes the ephemeral read's path in `secrets.tf`. Nothing else here names
Grafana.

## Problems

- P1: When OpenObserve is down, no alert reaches the operator, because every alert runs inside OpenObserve

## Goals

- G1: A dead OpenObserve is reported to Telegram from outside it, once when it goes down and once when it comes back

## Outcomes

### O1: A periodic job on jetson-orin-nano reports OpenObserve going down and coming back to Telegram
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/applications/services/openobserve-watcher.hcl`, `deployments/applications/services.tf`, `deployments/infrastructure/services.tf`, `deployments/applications/secrets.tf`, `new:cli/tests/test_openobserve_watcher.py`
- checked by: a test on the jobspec and its Terraform (periodic every five minutes with prohibit_overlap, pinned to jetson-orin-nano, mounts the state volume declared in the infrastructure root, runs the task as `user = "root"`, reads the token from `default/openobserve-watcher/telegram` through a template and never on a command line, image pinned by digest), and one stopped-OpenObserve check producing one down message, a quiet next run, and one back message
- seen by: operator

### O2: The OpenObserve component page and the node pages say what watches OpenObserve and where it runs
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `.okf/components/openobserve.md`, `.okf/nodes/placement.md`, `.okf/nodes/jetson-orin-nano.md`, `.okf/components/host-volumes.md`, `.okf/architecture/deployment-layers.md`
- checked by: `kmctl check` passes and the Alerts section no longer says Grafana is the only cover for a dead OpenObserve, and the host volume count in `deployment-layers.md` and the list in `host-volumes.md` include `openobserve_watcher_state`
- seen by: operator

## Could invalidate this plan

- R1: jetson-orin-nano may lack outbound HTTPS to api.telegram.org or the unallocated memory and CPU for a 32 MB, 50 MHz job, which would move the job to another node. Settled by spike:openobserve-watcher/1: TLS to api.telegram.org returned HTTP 302 from 192.168.2.46, and jetson showed 1155 MB and 5368 MHz unallocated. Settled by spike:openobserve-watcher/1: jetson reached api.telegram.org over TLS (HTTP 302) and had 1155 MB and 5368 MHz unallocated on 2026-12-10.
