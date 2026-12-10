---
type: eval
title: 'Eval: openobserve-log-dashboards'
description: 'Definition of done for openobserve-log-dashboards: 5 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-10T10:16:30+00:00'
slug: openobserve-log-dashboards
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.5
  hash: c9838e13e7671b5b2c9e25ae8f306e59007868c991f0da1647e147255a775003
  at: '2026-12-10T10:16:30+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: for each of the 12 Grafana dashboard files, every panel whose datasource type is loki has a same-titled OpenObserve panel with queryType sql and stream_type logs on stream nomad or journal; the quoted-title escape is allowed only for "Live tail" and "Error tail" in logs.json
  Fails when: a Grafana log panel has no same-titled SQL logs panel on nomad or journal, or another panel uses the escape
- r2: O1: no OpenObserve dashboard description holds "logs are not in OpenObserve" or "come with loop ticket openobserve-log-dashboards", and each of the 12 files sets defaultDatetimeDuration to relative 1h
  Fails when: an old sentence remains, or a file's default range is missing, absolute, or other than 1h
- r3: O1: no OpenObserve log query holds LogQL, filters on job, or uses re_match( with \b; the PromQL-only check still covers the non-log panels; logs.json is a v8 dashboard with no template variables
  Fails when: any such query appears, a metric panel is not PromQL, or logs.json is not v8 or has variables
- r4: O2: gates pass and the knowledge page and monitoring reference say log panels are in OpenObserve
  Fails when: just pre_commit, the cli tests or kmctl check fails, or .okf/components/openobserve.md or docs/reference/monitoring.md still says logs are not in OpenObserve
- r5 (judgment): after the apply, every kept log panel shows lines or counts for the last hour, each dashboard opens on the last hour, and OpenObserve shows no OOM kill or restart for a day
  Fails when: a kept log panel is empty or errors with logs flowing, a dashboard opens on another range, or OpenObserve restarts
