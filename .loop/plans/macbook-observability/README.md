---
type: plan
title: 'Plan: macbook-observability'
description: "The MacBook has the same metrics, logs, trace intake, dashboards and alerts as every other node."
slug: macbook-observability
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-down-alert]
priority: 1
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T20:04:31+00:00'
---

# macbook-observability

Relayed from: none

## Intent

The operator: "I need full observability there". Every other node runs node exporter, Alloy and an
OpenTelemetry Collector, and Prometheus scrapes its Nomad client. `hermes-macbook` has none of it, so since
the move Hermes's logs stay on the Mac, and no panel or alert on nodes covers it.

A Nomad job `macbook-observability` in the infrastructure root runs the three programs natively
(`raw_exec`, pool `macbook`), because a container in the VM would measure the VM. `macos_node` installs the
official builds for Intel Macs, pinned by checksum, the collector and Alloy in the versions the cluster runs.

- **Metrics.** Prometheus scrapes node exporter (9100) and the Nomad client (4646) as node
  `hermes-macbook`. macOS has no `node_memory_MemTotal_bytes` or `node_memory_MemAvailable_bytes`, so two
  recording rules in Prometheus make them from the Mac's own names. Available is the total without app
  memory, wired and compressed memory, which is how Activity Monitor counts. The dashboards and the alerts
  `NodeDown`, `NodeCPUHigh`, `NodeMemoryHigh` and `NodeDiskLow` then work unchanged, but for one panel:
  disk I/O in "Node Detail" lists devices by name, and gets the Mac's `disk0`. Node exporter leaves out
  the volumes that share one disk, so a full disk gives one alert, and the battery's serial number.
- **Hosts page.** The collector sends the same six metrics as `otel-hostmetrics`, with `os.type` darwin.
- **Logs.** Alloy sends the logs of the Mac's jobs, Hermes and the sandbox included, to the stream `nomad`
  with the same columns, `nomad_job` too. The Mac has no journald: the logs of the Nomad agent and of the
  VM go to the stream `journal`, with their names as `unit`.
- **Traces.** Alloy listens for OTLP on loopback 4319 and 4320, as on every node.
- **Firewall.** pf on the Mac lets only 192.168.2.47 reach 9100. ufw on 192.168.2.29 admits the Mac to
  OpenObserve's port 5080, which it drops today.

The Mac has no Consul agent, so the job registers no Consul service.

Not in this ticket: macOS's unified log (very large), temperature sensors (node exporter has none on a Mac),
and the inside of the VM beyond what Nomad reports for its containers.

## Problems

- P1: The MacBook sends no metrics, so its load, memory and disk are unseen and no node alert covers it.
- P2: Logs of Hermes, its sandbox and the Mac's own agents are not in OpenObserve.
- P3: A program on the Mac has nowhere to send traces.

## Goals

- G1: The operator watches the MacBook in the same places as every other node.

## Outcomes

### O1: The node dashboards, the Hosts page and the four node alerts cover hermes-macbook
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `new:deployments/infrastructure/services/macbook-observability.hcl`, `deployments/infrastructure/services/prometheus/prometheus.yml`, `new:deployments/infrastructure/services/prometheus/rules.yml`, `deployments/infrastructure/services/prometheus.hcl`, `deployments/infrastructure/services.tf`, `deployments/infrastructure/secrets.tf`, `deployments/applications/secrets.tf`, `bootstrap/roles/macos_node/tasks/main.yml`, `bootstrap/roles/macos_node/defaults/main.yml`, `bootstrap/roles/macos_hermes/templates/hermes.pf.j2`, `deployments/applications/services.tf`, `cli/tests/test_openobserve.py`, `deployments/applications/openobserve/dashboards/node-detail.json`, `docs/reference/monitoring.md`, `.okf/nodes/macbook.md`
- checked by: tests of the rendered job, scrape config and rules, and a live look at each metric in Prometheus and OpenObserve
- seen by: operator

### O2: Logs of the Mac's jobs and agents are in OpenObserve with the usual columns
- kind: behaviour
- goal: G1
- fixes: P2
- needs: O1
- touches: `new:deployments/infrastructure/services/macbook-observability.hcl`, `deployments/infrastructure/machine_roles.tf`
- checked by: tests of the rendered Alloy config, and a live line of each source
- seen by: operator

### O3: A trace sent to loopback on the Mac arrives in OpenObserve
- kind: behaviour
- goal: G1
- fixes: P3
- needs: O1
- touches: `new:deployments/infrastructure/services/macbook-observability.hcl`
- checked by: one test span, live
- seen by: calling code

## Could invalidate this plan

- R1: The three programs might not run on an Intel Mac, or report names the dashboards do not know. They run,
  and only the memory names differ: spike:macbook-observability/1.
