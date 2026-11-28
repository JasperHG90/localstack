---
type: architecture
title: The cluster as C4 diagrams
description: "C4 System Context and Container diagrams for the homelab cluster, in Mermaid: who and what the cluster talks to, then every Nomad job both Terraform roots deploy, split into edge and identity, data and the ov-sync path, AI services, and observability. Replaces the PNGs that showed MinIO, MLFlow and Phoenix."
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
---

# The cluster as C4 diagrams

The cluster is one software system: about 30 Nomad jobs on five nodes, plus
Vault, Nomad and Consul installed by Ansible. The System Context diagram
shows who uses it and which outside services it depends on. Four Container
diagrams then show every Nomad job, grouped by subsystem so each stays
readable. `cli/tests/test_cluster_c4.py` fails when a `nomad_job` in either
root has no container here, so a new job cannot land without its box.

memex is staged, not running: its `nomad_job` is commented out in
`deployments/applications/services.tf`, so it appears on no diagram.

## System Context

```mermaid
C4Context
    title System Context diagram for the homelab cluster

    Person(operator, "Operator", "Runs the lab, uses the dashboards and agents, syncs notes")

    System(lab, "Homelab cluster", "Nomad, Vault and Consul on five nodes, running storage, OpenViking, AI agents and monitoring")

    System_Ext(github, "GitHub", "Repositories, Actions workflows and the ghcr.io image registry")
    System_Ext(tailscale, "Tailscale", "Tailnet that reaches the LAN through firebat")
    System_Ext(letsencrypt, "Let's Encrypt", "Certificate authority for the edge wildcard certificate")
    System_Ext(transip, "TransIP", "DNS provider that holds the DNS-01 challenge records")
    System_Ext(gcs, "Google Cloud Storage", "Off-site backup bucket")
    System_Ext(llms, "LLM providers", "Ollama Cloud, Gemini and Typesafe model APIs")
    System_Ext(telegram, "Telegram", "Receives Grafana alerts")

    Rel(operator, lab, "Signs in, deploys and syncs folders through", "HTTPS")
    Rel(github, lab, "CI jobs sync docs and call Vault through", "HTTPS over Tailscale")
    Rel(lab, github, "Pulls images from", "HTTPS")
    Rel(operator, tailscale, "Reaches the LAN remotely through", "WireGuard")
    Rel(lab, letsencrypt, "Requests certificates from", "ACME/HTTPS")
    Rel(lab, transip, "Writes challenge records to", "HTTPS API")
    Rel(lab, gcs, "Copies nightly backups to", "HTTPS")
    Rel(lab, llms, "Sends model calls to", "HTTPS")
    Rel(lab, telegram, "Sends alerts to", "HTTPS")

    UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

Blue boxes are the cluster and its user. Grey boxes are outside services the
operator does not run.

## Containers: edge and identity

```mermaid
C4Container
    title Container diagram for the homelab cluster: edge and identity

    Person(operator, "Operator", "Uses the browser surfaces and the localstack CLI")
    System_Ext(letsencrypt, "Let's Encrypt", "Certificate authority")
    System_Ext(transip, "TransIP", "DNS provider")

    System_Boundary(lab, "Homelab cluster") {
        Container(haproxy, "HAProxy", "HAProxy 3.1 on firebat", "Terminates TLS for *.lab.orangecluster.nl and routes by host name")
        Container(acme, "acme", "lego batch job", "Renews the wildcard certificate by DNS-01 and stores it in Vault")
        Container(vault, "Vault", "Installed by Ansible", "Secrets, human login, OIDC provider and workload identity tokens")
        Container(nomad, "Nomad", "Installed by Ansible", "Schedules every job on this page and the others")
        Container(consul, "Consul", "Installed by Ansible", "Service catalog, health checks and Terraform state")
        Container(oauth2_proxy, "oauth2-proxy (dash)", "oauth2-proxy 7.13", "Signs the operator in with Vault OIDC before dash")
        Container(oauth2_proxy_registry_ui, "oauth2-proxy (registry-ui)", "oauth2-proxy 7.13", "Signs the operator in with Vault OIDC before registry-ui")
        Container(dash, "dash", "React and Python", "Cluster dashboard of job and service tiles")
        Container(registry_ui, "registry-ui", "React and Python", "Browses images in the OCI registry")
        ContainerDb(registry, "registry", "Distribution 3.1", "OCI image registry, stored in SeaweedFS")
    }

    Rel(operator, haproxy, "Opens lab sites through", "HTTPS")
    Rel(haproxy, vault, "Routes vault.lab to", "HTTP")
    Rel(haproxy, nomad, "Routes nomad.lab to", "HTTP")
    Rel(haproxy, consul, "Routes consul.lab to", "HTTP")
    Rel(haproxy, oauth2_proxy, "Routes dash.lab to", "HTTP")
    Rel(haproxy, oauth2_proxy_registry_ui, "Routes registry-ui.lab to", "HTTP")
    Rel(haproxy, registry, "Routes registry.lab to", "HTTP")
    Rel(oauth2_proxy, dash, "Forwards signed-in requests to", "HTTP")
    Rel(oauth2_proxy_registry_ui, registry_ui, "Forwards signed-in requests to", "HTTP")
    Rel(oauth2_proxy, vault, "Verifies sign-in with", "OIDC")
    Rel(registry_ui, registry, "Lists repositories and tags from", "HTTP")
    Rel(dash, nomad, "Reads job state from", "HTTP API")
    Rel(acme, letsencrypt, "Requests certificates from", "ACME/HTTPS")
    Rel(acme, transip, "Writes DNS-01 records to", "HTTPS API")
    Rel(acme, vault, "Stores the certificate in", "HTTP API")
    Rel(haproxy, vault, "Reads the certificate from", "Nomad template")

    UpdateLayoutConfig($c4ShapeInRow="4", $c4BoundaryInRow="1")
```

Grey boxes are outside services. The S3, Grafana, Bifrost and OpenViking
routes on HAProxy are drawn on the diagrams that hold their backends.

## Containers: data and the ov-sync path

```mermaid
C4Container
    title Container diagram for the homelab cluster: data and the ov-sync path

    Person(operator, "Operator", "Syncs local folders with ovsq and reads OpenViking in the browser")
    System_Ext(github, "GitHub Actions", "CI workflows that sync repository folders")
    System_Ext(gcs, "Google Cloud Storage", "Off-site backup bucket")

    System_Boundary(lab, "Homelab cluster") {
        ContainerDb(seaweedfs, "SeaweedFS", "SeaweedFS 4.48 on orangepi4a", "S3 object store whose receiver task publishes ov-sync bucket events")
        ContainerQueue(nats, "NATS", "NATS 2.10 JetStream on radxa", "Holds the OV_SYNC stream of bucket events")
        Container(ov_sync_consumer, "ov-sync-consumer", "Go", "Applies ov-sync bucket changes to OpenViking")
        Container(openviking, "OpenViking", "Python on radxa", "Context database for agents, API on port 1933")
        ContainerDb(postgres, "PostgreSQL", "pgvector on Postgres 18", "Databases for OpenViking, Bifrost and staged apps")
        ContainerDb(redis, "Redis", "Redis 7", "Cache for embark")
        Container(ov_dash, "ov-dash", "Web app on orangepi4a", "Browser view of OpenViking")
        Container(ov_carry_over, "ov-carry-over", "rclone batch job", "One-off copy of kept trees into the v2 store")
        Container(backup_postgres, "backup-postgres", "pg_dump and rclone batch job", "Nightly database dump to GCS")
        Container(backup_s3, "backup-s3", "rclone batch job", "Nightly copy of durable buckets to GCS")
        Container(restore_s3, "restore-s3", "rclone batch job", "Copies a bucket back from GCS on demand")
    }

    Rel(github, seaweedfs, "Uploads changed files to", "S3/HTTPS")
    Rel(operator, seaweedfs, "Uploads folders with ovsq to", "S3/HTTPS")
    Rel(seaweedfs, nats, "Publishes bucket events to", "NATS")
    Rel(nats, ov_sync_consumer, "Delivers bucket events to", "NATS")
    Rel(seaweedfs, ov_sync_consumer, "Serves changed objects to", "S3")
    Rel(ov_sync_consumer, openviking, "Writes and deletes resources in", "HTTP API")
    Rel(openviking, postgres, "Stores its index in", "SQL")
    Rel(openviking, seaweedfs, "Stores files in", "S3")
    Rel(operator, ov_dash, "Browses OpenViking through", "HTTPS via HAProxy")
    Rel(openviking, ov_dash, "Serves resources to", "HTTP API")
    Rel(ov_carry_over, seaweedfs, "Copied the old store within", "S3")
    Rel(postgres, backup_postgres, "Streams a dump to", "SQL")
    Rel(backup_postgres, gcs, "Uploads dumps to", "HTTPS")
    Rel(seaweedfs, backup_s3, "Serves durable buckets to", "S3")
    Rel(backup_s3, gcs, "Uploads copies to", "HTTPS")
    Rel(gcs, restore_s3, "Serves backed-up objects to", "HTTPS")
    Rel(restore_s3, seaweedfs, "Writes restored objects to", "S3")

    UpdateLayoutConfig($c4ShapeInRow="4", $c4BoundaryInRow="1")
```

Grey boxes are outside services. Arrows point in the direction data moves.
Redis is drawn here because it is a data store. embark, its only client, is on
the AI diagram.

## Containers: AI services

```mermaid
C4Container
    title Container diagram for the homelab cluster: AI services

    Person(operator, "Operator", "Talks to the Hermes agent from Hermes Desktop")
    System_Ext(llms, "LLM providers", "Ollama Cloud, Gemini and Typesafe model APIs")

    System_Boundary(lab, "Homelab cluster") {
        Container(hermes, "Hermes", "Python agent on radxa", "AI agent that saves to and recalls from OpenViking")
        Container(bifrost, "Bifrost", "Bifrost LLM gateway on radxa", "Routes model calls by complexity to providers and embark")
        Container(embark, "embark", "Model server on the Jetson GPU", "Serves embedding and rerank models")
        Container(driftwatch, "driftwatch", "Python", "Daily check that embark's embeddings have not drifted")
        Container(openviking, "OpenViking", "Python on radxa", "Context database for agents")
        ContainerDb(redis, "Redis", "Redis 7", "Cache for embark")
    }

    Rel(operator, hermes, "Chats with", "HTTPS via HAProxy")
    Rel(hermes, bifrost, "Sends model calls to", "OpenAI API/HTTP")
    Rel(hermes, openviking, "Saves and searches context in", "HTTP API")
    Rel(openviking, bifrost, "Sends embedding and summary calls to", "OpenAI API/HTTP")
    Rel(bifrost, llms, "Forwards model calls to", "HTTPS")
    Rel(bifrost, embark, "Forwards embedding and rerank calls to", "HTTP")
    Rel(embark, redis, "Caches results in", "RESP")
    Rel(driftwatch, embark, "Probes embeddings from", "HTTP")

    UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

Grey boxes are outside services. Bifrost also stores its config in
PostgreSQL, drawn on the data diagram.

## Containers: observability

```mermaid
C4Container
    title Container diagram for the homelab cluster: observability

    Person(operator, "Operator", "Reads dashboards and receives alerts")
    System_Ext(telegram, "Telegram", "Alert channel")

    System_Boundary(lab, "Homelab cluster") {
        Container(node_exporter, "node-exporter", "System job on every node", "Exposes host metrics")
        Container(alloy, "Alloy", "System job on every node", "Ships allocation logs, journal logs and traces")
        Container(prometheus, "Prometheus", "Prometheus 3.2", "Scrapes and stores metrics")
        ContainerDb(loki, "Loki", "Loki 3.4", "Stores logs in SeaweedFS")
        ContainerDb(tempo, "Tempo", "Tempo 2.10", "Stores traces in SeaweedFS")
        Container(grafana, "Grafana", "Grafana 11.5", "Dashboards and alert rules")
        ContainerDb(seaweedfs, "SeaweedFS", "SeaweedFS 4.48", "Object store behind Loki and Tempo")
    }

    Rel(prometheus, node_exporter, "Scrapes", "HTTP")
    Rel(alloy, loki, "Pushes logs to", "HTTP")
    Rel(alloy, tempo, "Forwards traces to", "OTLP")
    Rel(loki, seaweedfs, "Stores chunks in", "S3")
    Rel(tempo, seaweedfs, "Stores traces in", "S3")
    Rel(grafana, prometheus, "Queries metrics from", "PromQL/HTTP")
    Rel(grafana, loki, "Queries logs from", "LogQL/HTTP")
    Rel(grafana, tempo, "Queries traces from", "HTTP")
    Rel(grafana, telegram, "Sends alerts to", "HTTPS")
    Rel(operator, grafana, "Reads dashboards in", "HTTPS via HAProxy")

    UpdateLayoutConfig($c4ShapeInRow="4", $c4BoundaryInRow="1")
```

Grey boxes are outside services. Prometheus also scrapes Nomad, Consul,
HAProxy, PostgreSQL, SeaweedFS, Tempo, Bifrost and OpenViking. Those arrows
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

Layer boundaries are on [the three deployment layers](deployment-layers.md).
