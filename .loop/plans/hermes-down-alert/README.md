---
type: plan
title: 'Plan: hermes-down-alert'
description: "The operator gets a Telegram alert when Hermes or its sandbox on the MacBook stops, and Hermes knows that it can fill in web forms."
slug: hermes-down-alert
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-apple-tools]
priority: null
tags:
- plan
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T19:55:14+00:00'
---

# hermes-down-alert

Relayed from: none

## Intent

The operator asked for the setup on the Mac to be finished, tool integrations included. Two small things are left.

**Nobody hears it when the Mac stops.** The Mac runs no node exporter and no Alloy, so no alert covers it, and
its Nomad metrics are not scraped. Nomad's server already reports for each job how many allocations run, and
Prometheus stores that. An alert in OpenObserve, `HermesDown`, fires for each group of the jobs `hermes`
(`hermes` and `tunnel`) and `hermes-runtime` (`runtime`) that has had none for five minutes. The alert goes
through the other bot, so it also arrives when Hermes itself is dead.

Prometheus must pass the metric `nomad_nomad_job_summary_running` on to OpenObserve. Its name joins the one
keep rule, for every job, because ADR 0048 lets that rule look at the name and the scrape job only. The
plan's reviewer counted 133 more live series, 2,427 of the 3,000 that are allowed.

**Web automation works, and Hermes does not know it.** The browser tool in the sandbox only reads pages. A
Playwright script run with `/opt/browser/bin/python` can click and fill in forms, which was tried on
2026-12-30. It has to start `/usr/bin/chromium` with `--no-sandbox`, as `browse` does. `SOUL.md` gets that
sentence.

Not in this ticket: metrics or logs of the Mac itself (CPU, disk, temperature).

## Problems

- P1: When Hermes or its sandbox stops, or the whole Mac does, the operator is not told.
- P2: Hermes does not know that it can click and fill in forms on the web.

## Goals

- G1: The operator can rely on the Mac setup without looking after it, and Hermes uses all it can do.

## Outcomes

### O1: Five minutes without a running group of hermes or hermes-runtime sends a Telegram alert
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/openobserve/alerts/cluster-health.json`, `deployments/infrastructure/services/prometheus/prometheus.yml`, `cli/tests/test_openobserve_alerts.py`, `cli/tests/test_openobserve_dashboards.py`, `.okf/nodes/macbook.md`, `docs/reference/monitoring.md`
- checked by: tests of the query and the relabelling, and one live look that the metric arrives in OpenObserve and the alert is there and quiet
- seen by: operator

### O2: Hermes is told how to fill in a web form
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `deployments/applications/services/hermes/SOUL.md`
- checked by: a test of the text, and one form filled in through the live gateway
- seen by: operator

## Could invalidate this plan

- R1: Nomad's count could stay at one when the Mac is gone, or drop for five minutes on every deployment. It
  does neither: spike:hermes-down-alert/1.
