---
type: eval
title: 'Eval: tempo-to-openobserve'
description: 'Definition of done for tempo-to-openobserve: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T13:04:52+00:00'
slug: tempo-to-openobserve
signoff:
  signer: delegated:jasperginn@gmail.com/coordinator
  hash: 7acacb102f248dd795ea2c11e64c267200ef0e7a6f5b83bb723b4526298cb519
  at: '2026-12-08T13:04:52+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: OpenViking's ov.conf.json sends traces to Alloy at 127.0.0.1:4319, and check_openviking_config.py refuses a config that names 192.168.2.47:4317 or any other non-loopback trace endpoint
  Fails when: ov.conf.json names an endpoint other than 127.0.0.1:4319, or the config check accepts 192.168.2.47:4317
- r2: the grafana job installs yesoreyeram-infinity-datasource 3.7.1 and provisions an OpenObserve traces datasource that logs in as the non-root OpenObserve user grafana, whose password the infrastructure root writes at default/grafana/openobserve and the jobspec reads from Vault into secureJsonData, with jsonData.allowedHosts naming only the _search path prefix; the five Tempo panels in openviking.json use that datasource with SQL against _search?type=traces
  Fails when: the plugin or its version is missing, the password is a literal or not under default/grafana/, the datasource logs in as root, allowedHosts names a bare host, or any of the five panels still names the tempo datasource or a TraceQL query
- r3: the Loki datasource's trace_id derived fields link to the trace in OpenObserve's UI instead of the Tempo datasource
  Fails when: a derived field still points at datasourceUid tempo, or its URL does not open OpenObserve's trace view for the trace id
- r4: Prometheus scrapes OpenObserve's /metrics, and a Grafana alert rule sends to telegram-default when OpenObserve stops ingesting traces or reports ingestion errors; TempoTracesDropped stays
  Fails when: the scrape job or the new rule is missing, the rule names another contact point, or TempoTracesDropped is removed
- r5: repo hooks, the CLI suite and the knowledge bundle pass
  Fails when: just pre_commit, the CLI suite or kmctl check fails
- r6 (judgment): after the apply, all five OpenViking trace panels show data for the last 24 hours, a hand-built Loki log line carrying a real OpenObserve trace_id links to that trace in OpenObserve, OpenViking spans arrive in both Tempo and OpenObserve, an Infinity query to an OpenObserve path outside _search is refused, and the new alert fires to Telegram while Alloy's OpenObserve exporter points at a closed port
  Fails when: a panel is empty or errors, the link does not open the trace, OpenViking spans are missing from either store, a non-search path is reachable through Grafana, or no Telegram message arrives
