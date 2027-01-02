---
type: eval
title: 'Eval: alloy-down-alert'
description: 'Definition of done for alloy-down-alert: 3 row(s).'
tags:
- eval
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-02T07:49:44+00:00'
slug: alloy-down-alert
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus/5.6
  hash: dddb36b82d54c59dd8f8547a1fe155fdaec4386fe92186466933f72792b7fd9a
  at: '2027-01-02T07:49:44+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: The AlloyDown query returns exactly one series per Nomad node that is up and runs no task called alloy, carrying that node's instance label.
  Fails when: New test test_alloy_down_fires_only_for_an_up_node_without_alloy is missing, or evaluating the AlloyDown PromQL from cluster-health.json over one set of fed series returns any instances other than exactly the up node without Alloy. The set holds: an up node (up{job=nomad} 1) whose nomad_client_allocs_memory_rss has task alloy under exported_job alloy; an up node whose only nomad_client_allocs_memory_rss series are for other tasks; a down node (up{job=nomad} 0) with no alloy series; an up MacBook node whose task alloy has exported_job macbook-observability; and an up target of another scrape job with no alloy series.
- r2: AlloyDown is a warning that waits 10 minutes, and its text names the node and the command that fixes it.
  Fails when: New test test_alloy_down_warns_after_ten_minutes_and_gives_the_fix is missing, or the AlloyDown alert in cluster-health.json is absent or not enabled, its pending_period_sec is not 600, its destinations are not exactly [telegram], its description does not start with '[warning] ', or its description lacks the literal {instance} or the literal `nomad job eval alloy` in backticks.
- r3: Both backup alerts tell the reader to check AlloyDown for ubuntu, and still fire on the same query.
  Fails when: New test test_backup_missed_alert_description_points_at_alloy_down, parametrized over BackupPostgresMissed and BackupS3Missed, is missing, or for either alert no single sentence of the description in backups.json contains both AlloyDown and ubuntu, or its query_condition.sql differs from the exact string it has before this ticket (written out in the test).
