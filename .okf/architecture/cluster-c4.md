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

Purple boxes are outside services. The S3, agentgateway and OpenViking
routes on HAProxy are drawn on the diagrams that hold their backends.
OpenObserve appears twice: here, routed straight from HAProxy, and on the
observability diagram with its bucket. Dex, on ubuntu, signs people in to
OpenObserve through Vault; both its calls to Vault and OpenObserve's calls to
it go through HAProxy.

## Containers: data and the ov-sync path

![Container diagram: data and the ov-sync path](cluster-c4/data.drawio.png)

Purple boxes are outside services. Arrows point in the direction data moves.
Redis is on the AI diagram, beside embark, its only client.

## Containers: AI services

![Container diagram: AI services](cluster-c4/ai.drawio.png)

Purple boxes are outside services. agentgateway asks
[llm-guard](/components/llm-guard.md) about each prompt, and llm-guard asks its
model through agentgateway. That second call is a decision call, which
agentgateway never sends to llm-guard, so the two do not loop. Hermes,
OpenViking, OpenObserve and llm-guard reach agentgateway through a sidecar that adds their Vault token, and then HAProxy,
which serves the gateway's name. Both are left out, as is the way back: other
agents send Hermes tasks through agentgateway
([Hermes over A2A](/components/agentgateway.md#hermes-over-a2a)).

## Containers: observability

![Container diagram: observability](cluster-c4/observability.drawio.png)

Purple boxes are outside services. OpenObserve is the only trace store. Every
producer sends spans to Alloy on its own node, and Alloy forwards each span to
OpenObserve. Alloy also sends every log line to OpenObserve, the only log store
since Loki was removed on 2026-12-11. Prometheus remote-writes to OpenObserve
only the metrics its dashboards and alerts query. `otel-hostmetrics` sends each
node's CPU, memory, filesystem, load and network metrics to OpenObserve for its
Infra > Hosts page, and `otel-postgres` sends firebat's Postgres samples and
metrics for its Infra > Databases page. A sidecar in the Alloy job asks Nomad
for its node's allocations, so Alloy can label each task's log lines with the
job that ran it. On the MacBook, `macbook-observability` does the work of
`node-exporter`, Alloy and `otel-hostmetrics`. The operator reads every
dashboard, log, trace and alert in OpenObserve, which sends alerts to Telegram.
Grafana, which used to query Prometheus and Loki, was removed on 2026-12-11.
OpenFGA, on loopback beside OpenObserve, holds its role bindings in the
PostgreSQL drawn on the data diagram. `openobserve-watcher` checks OpenObserve's
health from jetson-orin-nano and messages Telegram when it goes down or comes
back, since OpenObserve's own alerts stop with it. `openobserve-dataset-feeder`,
also on jetson-orin-nano, copies OpenViking tool calls, the prompts llm-guard
scored and the loop harness's judgements from the traces into three OpenObserve
datasets every 5 minutes. The analyst reads the AI traces in OpenObserve when the
operator asks it something, and runs experiments there when they ask for one. Its
daily report is off. The analyst is not drawn, because it is no Nomad
job: it runs with the rest of the cluster maintainer on
[orange-pi-rv2](/nodes/orange-pi-rv2.md), and the [cluster maintainer's
README](../../applications/cluster-maintainer/README.md) has its diagrams.
Prometheus also scrapes Nomad, Consul, HAProxy, PostgreSQL, SeaweedFS,
OpenObserve, agentgateway, OpenViking and the oMLX exporter on 192.168.2.14,
outside the cluster. Those arrows are left out to keep the diagram readable.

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
