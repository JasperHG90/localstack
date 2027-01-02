---
type: plan
title: 'Plan: alloy-down-alert'
description: Warn on Telegram when a Nomad node runs no Alloy, and make the backup alerts point at that cause.
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T07:48:08+00:00'
slug: alloy-down-alert
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# alloy-down-alert

Relayed from: none

## Intent

On 2027-01-02 the system job `alloy` had no allocation on `ubuntu`, while the
node was ready, its `alloy_data` volume was ready and a dry run placed the job.
The newest surviving allocations of the other system jobs there date from the
node's reconnect on 2027-01-01 12:25 UTC. `nomad job eval alloy` placed it at
once and it runs. Why the earlier allocation was missing is not proven: Nomad
had already garbage-collected its evaluation and any failed allocation.

Nothing reported the gap. The backup jobs run on `ubuntu`, and
`BackupPostgresMissed` and `BackupS3Missed` look for a success line in the
logs Alloy ships, so they fired although the operator reports the backups ran.

This ticket adds one PromQL alert, `AlloyDown`, to
`deployments/applications/openobserve/alerts/cluster-health.json`:

`up{job="nomad"} == 1 unless on(instance) nomad_client_allocs_memory_rss{task="alloy"}`

It yields one series per Nomad node that is up but reports no memory for a task
called `alloy`, so the message names the node. Read on 2027-01-02, all six
Nomad clients export that metric for that task, the MacBook under the job
`macbook-observability`. Both metrics are already in Prometheus's remote-write
keep list, so Prometheus does not change. A node that is down gives `up` 0 and
is left to `NodeDown`. The alert is a warning, pending for 10 minutes so a
reboot does not fire it, and its text gives the command that fixes it.

Both backup alerts' descriptions gain one sentence: with `AlloyDown` firing for
ubuntu, the logs are missing and the backup may be fine. Their queries stay.

It worked when the tests evaluate the query over a node without Alloy and get
that node only, and when OpenObserve holds the alert after the apply.

## Problems

- P1: A node can run without Alloy for hours and nothing alerts.
- P2: The backup alerts do not say that missing logs on ubuntu look the same as a missed backup.

## Goals

- G1: The operator learns which node stopped shipping logs, and can tell that apart from a missed backup.

## Outcomes

### O1: AlloyDown fires, naming the node, when a reachable Nomad node has run no Alloy for 10 minutes
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/openobserve/alerts/cluster-health.json`, `cli/tests/test_openobserve_alerts.py`, `docs/reference/monitoring.md`, `.okf/components/openobserve.md`
- checked by: a test evaluating the query over nodes with Alloy, without it, and down
- seen by: operator

### O2: Both backup alerts tell the reader to check AlloyDown for ubuntu first
- kind: support
- goal: G1
- fixes: P2
- needs: O1
- touches: `deployments/applications/openobserve/alerts/backups.json`, `docs/reference/gcs-backups.md`
- checked by: a test on both descriptions
- seen by: operator

## Could invalidate this plan

- none
