---
type: architecture
title: The cluster as C4 diagrams
description: "C4 System Context and Container diagrams for the homelab cluster, drawn in draw.io: who and what the cluster talks to, then every Nomad job both Terraform roots deploy, split into edge and identity, data and the ov-sync path, AI services, and observability. Each image carries its draw.io source."
tags: [architecture, c4, diagram, nomad, edge, openviking, observability]
status: stable
generated:
  by: claude-opus/5.5
  at: 2026-11-28
sources:
  - id: infra-services
    resource: deployments/infrastructure/services.tf
  - id: apps-services
    resource: deployments/applications/services.tf
  - id: haproxy
    resource: deployments/infrastructure/services/haproxy.hcl
  - id: c4-test
    resource: cli/tests/test_cluster_c4.py
  - id: c4-images
    resource: .okf/architecture/cluster-c4/
---

# The cluster as C4 diagrams

The cluster is one software system: about 30 Nomad jobs on five nodes, plus
Vault, Nomad and Consul installed by Ansible. The System Context diagram
shows who uses it and which outside services it depends on. Four Container
diagrams then show every Nomad job, grouped by subsystem so each stays
readable. `cli/tests/test_cluster_c4.py` fails when a `nomad_job` in either
root has no box here, so a new job cannot land without one.

Each diagram in `cluster-c4/` is a `.drawio` source and the `.drawio.png`
draw.io exports from it, with the source embedded. Edit the `.drawio`, never
the PNG: the `drawio-export` prek hook (`scripts/export_drawio.py`) writes
the PNG again and fails the commit so you stage it. It needs draw.io Desktop
only when a PNG is out of date (`just install_drawio`). A Nomad job's box
uses the job's resource name as its id, which is what the test reads, so
keep that id when you copy or redraw a box.

## System Context

![System Context diagram: the homelab cluster](cluster-c4/context.drawio.png)

Orange is the cluster. Purple boxes are outside services the operator does
not run.

## Containers: edge and identity

![Container diagram: edge and identity](cluster-c4/edge.drawio.png)

Purple boxes are outside services. The S3, Grafana, Bifrost and OpenViking
routes on HAProxy are drawn on the diagrams that hold their backends.
OpenObserve appears twice: here behind its oauth2-proxy, and on the
observability diagram with its bucket.

## Containers: data and the ov-sync path

![Container diagram: data and the ov-sync path](cluster-c4/data.drawio.png)

Purple boxes are outside services. Arrows point in the direction data moves.
Redis is on the AI diagram, beside embark, its only client.

## Containers: AI services

![Container diagram: AI services](cluster-c4/ai.drawio.png)

Purple boxes are outside services. Bifrost also stores its config in
PostgreSQL, drawn on the data diagram.

## Containers: observability

![Container diagram: observability](cluster-c4/observability.drawio.png)

Purple boxes are outside services. OpenObserve stores traces next to Tempo
until `tempo-removal` retires Tempo. Every producer sends spans to Alloy on
its own node, and Alloy forwards each span to both. Alloy also sends every
log line it pushes to Loki to OpenObserve, until `grafana-loki-removal`
retires Loki. Prometheus remote-writes
to OpenObserve only the metrics its dashboards and alerts query.
`otel-hostmetrics` sends each node's CPU, memory, filesystem, load and network
metrics to OpenObserve for its Infra > Hosts page, and `otel-postgres` sends
firebat's Postgres samples and metrics for its Infra > Databases page. A
sidecar in the Alloy job asks Nomad for its node's allocations, so Alloy can
label each task's log lines with the job that ran it. The
operator reads trace
dashboards and the Cluster Overview, Nomad and SeaweedFS dashboards in
OpenObserve, and everything in Grafana.
OpenFGA, on loopback beside OpenObserve, holds its role bindings in the
PostgreSQL drawn on the data diagram.
`openobserve-watcher` checks OpenObserve's health from jetson-orin-nano and
messages Telegram when it goes down or comes back, since OpenObserve's own
alerts stop with it.
`openobserve-agent`, also on jetson-orin-nano, is the o2-ai agent behind
OpenObserve's AI assistant: OpenObserve hands it questions on port 8004, and it
reads OpenObserve's data back over MCP and calls Bifrost, on the AI diagram,
for `deepseek-v4.1-flash`.
Prometheus also scrapes Nomad, Consul,
HAProxy, PostgreSQL, SeaweedFS, Tempo, OpenObserve, Bifrost and OpenViking. Those arrows
are left out to keep the diagram readable.

## Depicts

Entry points:

- `just apply` in each root, `deployments/infrastructure/justfile` and
  `deployments/applications/justfile`

Modules and files:

- Every `nomad_job` in `deployments/infrastructure/services.tf` and
  `deployments/applications/services.tf`, and the jobspecs under each root's
  `services/`
- The host routes in `deployments/infrastructure/services/haproxy.hcl`
- `cli/tests/test_cluster_c4.py`, which keeps the container list complete
- The five diagrams in `.okf/architecture/cluster-c4/` and
  `scripts/export_drawio.py`, which keeps each PNG in step with its source

Layer boundaries are on [the three deployment layers](deployment-layers.md).
