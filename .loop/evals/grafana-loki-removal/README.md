---
type: eval
title: 'Eval: grafana-loki-removal'
description: 'Definition of done for grafana-loki-removal: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:34:59+00:00'
slug: grafana-loki-removal
signoff:
  signer: delegated:jasperginn@gmail.com/grafana-removal-driver
  hash: d580c9d4ef64060f2670df9dc91c3c88966064b40afdd0f20745d27ed7696d9b
  at: '2026-12-11T10:34:59+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: No Terraform file, jobspec, edge config or test reads anything Grafana-only: no grafana nomad_job, host volume, Vault secret, OIDC client, firewall entry, haproxy ACL or backend, no services/grafana.hcl or services/grafana/ folder, and no infrastructure variable only Grafana read.
  Fails when: any of those Grafana pieces is still defined or present in either Terraform root
- r2: Both readers of OrangeClusterAlertBot's token in the applications root (the alert push and the watcher's write-only copy) read default/alerting/telegram, and nothing in deployments names default/grafana/telegram.
  Fails when: a reader still uses default/grafana/telegram, or either reader does not use default/alerting/telegram
- r3: The dash names no Grafana: tiles.json has no grafana tile, link or text, the alerting tile watches the openobserve job and links to OpenObserve, the frontend footnote names OpenObserve, and dash_frontend_version moved past 0.3.0 so the new image ships.
  Fails when: tiles.json or the frontend index.html mentions Grafana, the alerting tile does not watch openobserve, or dash_frontend_version is still 0.3.0
- r4: The OpenObserve parity tests still check the 13 dashboards and 32 alerts against what Grafana provisioned, from a frozen copy instead of the deleted Grafana folder.
  Fails when: a parity test reads the Grafana folder, or an OpenObserve dashboard or alert lacks its frozen Grafana twin
- r5 (judgment): A draft decision record says Grafana is removed without the soak, OpenObserve is the only dashboard and alert UI and Loki waits for loki-removal; docs/ and .okf/ pages no longer describe Grafana as running or name the old token path, and the Grafana sign-in how-tos are gone.
  Fails when: the record is missing, or a docs/ or current-state .okf/ page still tells a reader to use Grafana or default/grafana/telegram
- r6 (judgment): Applied live from checked plans: the grafana job is gone, grafana.lab.orangecluster.nl reaches no Grafana backend, the token sits at default/alerting/telegram and a test message sent with it reached the alert chat, the old path is deleted, the port-3000 ufw rules are gone, and the live dash shows no Grafana tile.
  Fails when: any of those live checks fails or was not run, with its output recorded in the review evidence
