---
type: decision
title: "ADR 0050: OpenObserve alerts are JSON files in git, pushed on every apply, and send to Telegram"
description: "Cluster alerts become OpenObserve PromQL alerts kept as JSON in git, pushed on every apply, sending to Telegram with the bot token from Vault."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-09T21:36:30Z
status: stable
sources:
  - resource: "deployments/applications/openobserve/alerts"
  - resource: "scripts/openobserve_push_alerts.sh"
  - resource: "cli/tests/test_openobserve_alerts.py"
related:
  - /decisions/0046-openobserve-dashboards-are-json-files-in-git-pushed-on-every-apply.md
  - /decisions/0048-openobserve-gets-only-the-metrics-its-views-query-within-3-000-series.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:22Z
---

# ADR 0050: OpenObserve alerts are JSON files in git, pushed on every apply, and send to Telegram

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

Every cluster alert was a Grafana rule, provisioned from
`alert-rules.yaml` and sent to Telegram through OrangeClusterAlertBot. The
operator decided on 2026-12-09 to retire Grafana, so the alerts need a new
home before it goes. OpenObserve already holds the metrics (ADR 0048) and the
dashboards (ADR 0046). It keeps alerts, destinations and templates in its own
database, where Terraform cannot see a UI edit or a wiped volume, and it has
no Terraform provider for them.

### Who this affects

The operator, who reads the alerts in Telegram, and anyone who adds or edits
an alert rule.

## Decision

Alerts are OpenObserve PromQL alerts kept as JSON in
`deployments/applications/openobserve/alerts/`. A script pushes them, with
one Telegram destination and one message template, on every applications
apply, the way ADR 0046 pushes dashboards. The bot token stays in Vault and
the script fills it in at push time.

Grafana goes, so its rules cannot stay. We rejected a relay job between
OpenObserve and Telegram: an `http` destination posts to the Bot API directly
(spike:openobserve-alerts/1). We rejected creating alerts in the UI, which a
wiped volume loses and a review never sees.

- Every alert **MUST** be a file in that folder; the push **MUST** leave an
  alert that matches its file alone, because a PUT resets its silence window
  and a firing alert notifies again (spike:openobserve-alerts/3).
- The push **MUST** find an alert by exact name and **MUST** fail when two
  share one, because OpenObserve names are not unique.
- The bot token and the root password **MUST NOT** reach git, a command line
  or the script's output.
- Each alert **MUST** put its whole message in a one-line `description` with
  no `"`, `<` or `&`, naming only labels its query returns. An alert
  **MUST NOT** override the shared template.
- Each query **MUST** filter, so an empty result means nothing fires, and an
  absence rule **MUST** look back at least 5 minutes, since remote_write
  sends in batches.
- `cli/tests/test_openobserve_alerts.py` checks the rules above.

## Consequences

### What becomes easier

- An alert change is a reviewed diff, and a wiped OpenObserve gets every
  alert back on the next apply.
- Alerts and dashboards read the same metrics, from one keep list.

### What becomes harder

- PromQL in OpenObserve has its own dialect: lowercase metric names, and no
  `__name__` regex the keep-list test can read.
- A change to an alert that is firing sends one repeat message.

### Risks we accept

- When OpenObserve is down, every alert stops. After Grafana goes, a check
  outside OpenObserve has to cover that; it ships as its own ticket.
- How OpenObserve escapes a description inside the JSON template is
  untested, so the descriptions avoid the characters that would need it.

## Revisit when

- OpenObserve gets a Terraform provider that manages alerts.
- Telegram stops being where the operator reads alerts.
