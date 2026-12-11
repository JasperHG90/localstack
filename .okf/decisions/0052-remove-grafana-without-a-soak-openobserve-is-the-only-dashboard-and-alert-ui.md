---
type: decision
title: "ADR 0052: Remove Grafana without a soak; OpenObserve is the only dashboard and alert UI"
description: "Grafana is removed on the operator's order of 2026-12-11 without the planned 7-day soak, after a twin check; Loki waits for its own ticket."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-11T10:46:44Z
status: stable
sources:
  - resource: "deployments/applications/openobserve"
  - resource: "deployments/applications/services.tf"
  - resource: "deployments/applications/secrets.tf"
  - resource: "deployments/infrastructure/services.tf"
related:
  - /decisions/0046-openobserve-dashboards-are-json-files-in-git-pushed-on-every-apply.md
  - /decisions/0050-openobserve-alerts-are-json-files-in-git-pushed-on-every-apply-and-send-to-telegram.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:24Z
---

# ADR 0052: Remove Grafana without a soak; OpenObserve is the only dashboard and alert UI

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

On 2026-12-09 the operator chose to move dashboards, alerts and logs off
Grafana to OpenObserve. The plan kept Grafana running for a 7-day soak, so
each OpenObserve twin could prove itself against the original first. On
2026-12-11 the operator ordered Grafana removed at once. Every Grafana
dashboard had a twin by then, and so did every alert except Tempo's three.
Grafana was also Loki's only reader in the cluster.

### Who this affects

- The operator, who reads dashboards and gets alerts in Telegram.
- Anyone who adds a dashboard, an alert or a log reader to the cluster.
- Tickets that planned work on Grafana: `tempo-removal` and `loki-removal`.

## Decision

We removed Grafana on 2026-12-11 without the soak. Before removal we checked
that each of its 13 dashboards and 32 of its 35 alert rules had an OpenObserve
twin. The three without one watch Tempo, which `tempo-removal` retires.
OpenObserve is now the only place to read dashboards and alerts.

The operator asked for the change now, and the twins already existed, built
from the same Prometheus metrics. A soak would have kept two alert engines
sending to one chat for a week. We rejected keeping Grafana as a
read-only fallback, because a second UI drifts from the first unnoticed. We
rejected removing Loki in the same change: the operator named only Grafana,
removing Loki deletes 30 days of logs, and another ticket was editing Alloy's
config at the time.

- A new dashboard or alert **MUST** be an OpenObserve JSON file in git,
  pushed on every apply (ADR 0046, ADR 0050).
- A second dashboard or alert UI **MUST NOT** be added without a new record.
- The alert bot's token **MUST** live at `default/alerting/telegram`, a path
  no job owns. A job that needs it **SHOULD** get a write-only copy under its
  own prefix, as `openobserve-watcher` does.
- Loki **MAY** keep running until `loki-removal` removes it.

## Consequences

### What becomes easier

- One place to look. A dashboard or alert lives in one folder and one UI.
- ubuntu, a Raspberry Pi 4B, frees Grafana's memory, host volume and port.
- One fewer OIDC client, edge route and Vault secret.

### What becomes harder

- The frozen copy of Grafana's rules and panel titles in
  `cli/tests/fixtures/grafana_parity.json` is now the only record of what
  Grafana showed. A gap found later has no running original to compare with.
- Reading Prometheus or Loki directly needs the SSH tunnel.

### Risks we accept

- Tempo has no alert until `tempo-removal` runs.
- A twin that matched by name and panel title may still differ in a way no
  soak caught, such as a threshold that never fired during the check.
- Loki runs with no reader in the cluster until `loki-removal`.

## Revisit when

- An OpenObserve alert misses an incident its Grafana twin would have caught.
- OpenObserve's license or free tier changes (ADR 0045).
- `loki-removal` or `tempo-removal` changes what OpenObserve must hold.
