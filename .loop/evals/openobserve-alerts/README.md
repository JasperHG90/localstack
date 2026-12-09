---
type: eval
title: 'Eval: openobserve-alerts'
description: 'Definition of done for openobserve-alerts: 12 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-09T19:57:13+00:00'
slug: openobserve-alerts
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: 49900813f04148b2485671b2a0778ea3ee8f4fd310352a772ca21967e4f149c3
  at: '2026-12-09T19:57:13+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the lowercased keep list in prometheus.hcl, with its [__name__, job] and [__name__, exported_job] keep shapes parsed, equals the set of lowercased metric names the OpenObserve dashboards and the alert files in deployments/applications/openobserve/alerts query
  Fails when: a metric is in the keep list but no dashboard or alert query, or in a dashboard or alert query but not the keep list, or a scoped keep entry is not parsed
- r2: against a fake OpenObserve API, scripts/openobserve_push_alerts.sh creates the Telegram destination and template by name when missing, leaves them alone when they match, and PUTs them when they differ; the root password and bot token reach it only on stdin and never appear on a command line or in output
  Fails when: the script POSTs an existing destination or template, PUTs a matching one, does not update a differing one, or the token or root password appears in any argv or in stdout or stderr
- r3: telegram.json defines one http destination that POSTs JSON to https://api.telegram.org/bot<token>/sendMessage, with the token filled in at push time, and one template whose text is "[OpenObserve] [{alert_status}] {alert_name}\n{alert_description}" with chat_id from the new chat id variable, no parse_mode and no {rows}
  Fails when: the destination is not an http POST of JSON to the Telegram sendMessage URL, a token is written in the file, the template text differs, or it carries parse_mode or {rows}
- r4: a terraform_data in deployments/applications/services.tf runs scripts/openobserve_push_alerts.sh on every apply (triggers_replace = timestamp()) after nomad_job.openobserve, and deployments/applications/variables.tf declares the Telegram chat id variable
  Fails when: the terraform_data is missing, is triggered by anything but timestamp(), does not depend on nomad_job.openobserve, runs another script, or the chat id variable is missing
- r5: every rule in alert-rules.yaml except TempoMemoryHigh, TempoOOMKilled and TempoTracesDropped has exactly one alert in cluster-health.json or retrieval-quality.json with the same name, 32 in all, each with pending_period_sec equal to its for, silence 30 for critical and 240 for warning, frequency 1 for cluster-health and 5 for retrieval-quality, promql_multi_alert and notify_on_recovery true, stream_name up, and no template override
  Fails when: a non-Tempo rule has no alert or two, a Tempo rule has one, the count is not 32, or any alert's pending_period_sec, silence, frequency, promql_multi_alert, notify_on_recovery, stream_name or template differs from that
- r6: each alert's description is one plain line holding its rule's severity, component, summary and description, contains no double quote, <, & or line break, and names only labels its query returns; its PromQL uses lowercase metric names, no bool comparison and no __name__ regex; and its promql_condition matches every value its filtered query returns
  Fails when: a description lacks the severity, component, summary or description text, holds a forbidden character or a line break, or names a label its query does not return; a query has a capital in a metric name, a bool comparison or a __name__ regex; or a condition would miss a value its query returns (such as 0 from up == 0)
- r7: OpenObserveTraceIngestFailing, rewritten without bool arithmetic, fires when retrievals happen with no trace ingest and when ingest reports errors, and stays quiet when neither holds
  Fails when: evaluating the rule's query on the three fed cases fires on the neither case or stays empty on either failure case
- r8: against a fake OpenObserve API, the push finds each alert by exact name among the alert_name_substring results, POSTs only when none matches, fails when two match exactly, compares the stored alert from GET by id with the file and PUTs only when they differ, and two pushes in a row leave one copy of each alert
  Fails when: the push picks a substring match that is not exact, POSTs an alert that exists, picks one of two exact matches instead of failing, PUTs an unchanged alert, or a second push duplicates or rewrites any alert
- r9: PrometheusDown is an absence rule over up{job="prometheus"}; ScrapeJobMissing and HAProxyDown are gated on up{job="prometheus"} being present; every absence rule looks back at least 5 minutes
  Fails when: PrometheusDown reads up{job="prometheus"} == 0 or any non-absence form, ScrapeJobMissing or HAProxyDown would fire while up{job="prometheus"} is absent, or an absence rule's lookback is under 5 minutes
- r10: repo hooks, the CLI suite and the knowledge bundle pass, with a draft decision record that supersedes ADR 0047's keep-list rule and records alerts as files in git pushed on every apply, and openobserve.md, observability-pipeline.md and docs/reference/monitoring.md saying alerts come from OpenObserve
  Fails when: just pre_commit, the CLI suite or kmctl check fails, the draft record is missing, or a named page still says alerts come only from Grafana
- r11 (judgment): before the apply, orangepi4a reaches api.telegram.org, and a live Prometheus count of the series the whole new keep rule selects is at or under 3,000 and recorded in the verdict, with any rule left in Grafana for budget named there
  Fails when: orangepi4a cannot reach api.telegram.org, the count is missing from the verdict or over 3,000, or a rule dropped for budget is not named
- r12 (judgment): after the applies, each added metric is queryable in OpenObserve's PromQL as root, a test alert reaches the Telegram chat with the [OpenObserve] prefix, OpenObserve lists 32 alerts, a second apply updates none, stopping node-exporter on one node for 6 minutes sends an [OpenObserve] NodeDown message beside Grafana's, stopping Prometheus for its pending duration sends one PrometheusDown and no ScrapeJobMissing or HAProxyDown, and the first alert whose description uses {value} or a label renders it filled in
  Fails when: an added metric is missing, no test message arrives or lacks the prefix, the alert count is not 32, the second apply changes an alert, no NodeDown message arrives, the Prometheus stop sends no PrometheusDown or any ScrapeJobMissing or HAProxyDown, or a message shows a literal {value} or {label}
