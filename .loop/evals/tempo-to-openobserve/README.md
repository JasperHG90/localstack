---
type: eval
title: 'Eval: tempo-to-openobserve'
description: 'Definition of done for tempo-to-openobserve: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T14:03:40+00:00'
slug: tempo-to-openobserve
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 83e8fddab8cfbfc00adb6ba1b245c1d7d40cc22dccd7cb5aac3d2b60e7fba570
  at: '2026-12-09T14:03:40+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: OpenViking's ov.conf.json sends traces to Alloy at 127.0.0.1:4319, and check_openviking_config.py refuses a config that names 192.168.2.47:4317 or any other non-loopback trace endpoint
  Fails when: ov.conf.json names an endpoint other than 127.0.0.1:4319, or the config check accepts 192.168.2.47:4317
- r2: deployments/applications/openobserve/dashboards/openviking-traces.json is an OpenObserve v8 dashboard titled "OpenViking traces" with five SQL panels on the default traces stream (keyword and diversity pass counts by ov_retrieval_outcome, p95 duration by operation_name for ov_postgres.* spans, average CAST keyword_hits and ov_postgres_rows), and a terraform_data in the applications root runs scripts/openobserve_push_dashboards.sh on every apply (triggers_replace = timestamp()) after the OpenObserve job; the script reads root from Vault and never puts a secret on a command line, creates a missing dashboard, PUTs with the current hash only when the stored panels differ from the file, leaves an identical one alone, and fails when the title matches more than one dashboard
  Fails when: a panel is missing or names another stream type, an average reads an attribute without CAST, the push is triggered by anything but timestamp(), a secret reaches argv, or the script POSTs when the dashboard exists, PUTs without hash, PUTs an identical dashboard, or picks one of several matches
- r3: the Loki datasource's trace_id derived fields link to the trace in OpenObserve's UI instead of the Tempo datasource
  Fails when: a derived field still points at datasourceUid tempo, or its URL does not open OpenObserve's trace view for the trace id
- r4: Prometheus scrapes OpenObserve's /metrics, and a Grafana alert rule sends to telegram-default when OpenObserve stops ingesting traces or reports ingestion errors; TempoTracesDropped stays
  Fails when: the scrape job or the new rule is missing, the rule names another contact point, or TempoTracesDropped is removed
- r5: repo hooks, the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r6 (judgment): after the apply, all five panels of the OpenViking traces dashboard in OpenObserve show data for the last 24 hours, OpenViking spans arrive in both Tempo and OpenObserve, a second apply leaves one dashboard with its hash unchanged, a panel edited in the UI is restored by the next apply, a hand-built Loki log line carrying a real OpenObserve trace_id links to that trace in OpenObserve, and the new alert fires to Telegram while Alloy's OpenObserve exporter points at a closed port
  Fails when: a panel is empty or errors, OpenViking spans are missing from either store, the second apply duplicates or rewrites the dashboard, the UI edit survives an apply, the link does not open the trace, or no Telegram message arrives
