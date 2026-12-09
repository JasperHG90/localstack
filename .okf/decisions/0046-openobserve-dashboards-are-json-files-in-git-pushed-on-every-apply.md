---
type: decision
title: "ADR 0046: OpenObserve dashboards are JSON files in git, pushed on every apply"
description: "OpenObserve trace dashboards are JSON files in git that a script pushes on every apply, instead of Grafana panels through the Infinity plugin."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-09T14:14:51Z
status: stable
sources:
  - resource: "deployments/applications/openobserve/dashboards"
  - resource: "scripts/openobserve_push_dashboards.sh"
related:
  - /decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md
  - /decisions/0044-a-credential-minted-outside-terraform-goes-into-a-kv-path-the-earlier-root-writes-as-a-placeholder.md
verified:
  - by: human:JasperHG90
    at: 2026-12-09T16:02:10Z
---

# ADR 0046: OpenObserve dashboards are JSON files in git, pushed on every apply

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

Tempo's five OpenViking trace panels had to move to OpenObserve before Tempo
goes (`tempo-to-openobserve`). Grafana could read OpenObserve through the
Infinity datasource plugin, which needs a plugin install, an OpenObserve
login for Grafana and a user to hold it. OpenObserve can draw the same panels
in its own dashboards, but it keeps them in its own database: Terraform has
no provider for them, a UI edit leaves no trace in git, and a wiped volume
loses them. Its API mints a new id on every POST
(spike:tempo-to-openobserve/4).

### Who this affects

The operator, who reads trace dashboards and applies the applications root,
and anyone adding a dashboard to OpenObserve, such as
`openobserve-metrics-dashboards`.

## Decision

Trace views live in OpenObserve's own dashboards. Each dashboard is one v8
JSON file in `deployments/applications/openobserve/dashboards/`.
`terraform_data.openobserve_dashboards` runs
`scripts/openobserve_push_dashboards.sh` on every apply, which finds each
dashboard by exact title in the folder `lab` and creates it, replaces it with
the current hash, or leaves it alone when it already matches. This keeps
dashboards in git and restores them after a UI edit or a lost volume.

We rejected Grafana panels through the Infinity plugin, because they need a
plugin, a stored OpenObserve password in Grafana and a user that exists only
for them. We rejected dashboards built by hand in the UI, because nothing
would rebuild them.

- A dashboard in the folder `lab` **MUST** come from a file in that directory;
  the push overwrites edits made in the UI.
- Titles in that directory **MUST** be unique: the push fails when a title
  matches more than one dashboard.
- The push **MUST NOT** PUT a dashboard that already matches its file, since
  every PUT changes the hash.
- The push **MUST** read root from Vault and pass it only on stdin.
- Hand-made dashboards **MAY** live in other folders.

## Consequences

### What becomes easier

- A dashboard change is a reviewed diff, and the next apply ships it.
- A wiped OpenObserve volume gets its dashboards back on the next apply.

### What becomes harder

- Every applications apply opens an SSH tunnel and calls the API once per
  file, and shows a replacement in the plan.
- Editing a panel means exporting it from the UI into the file. An edit left
  only in the UI is gone after the next apply.
- Trace panels and metric panels live in two UIs until metrics move too.

### Risks we accept

- The comparison checks only the values the file sets. A server-side field
  the file does not name can drift without a PUT.
- A new OpenObserve release could change the v8 shape or the API, which the
  push only finds at apply time.

## Revisit when

- A Terraform provider for OpenObserve dashboards appears.
- OpenObserve keeps dashboards in a store Terraform can read, or gives them
  stable ids.
