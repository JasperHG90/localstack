---
type: eval
title: 'Eval: openobserve-alloy-traces'
description: 'Definition of done for openobserve-alloy-traces: 6 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-08T21:16:08+00:00'
slug: openobserve-alloy-traces
signoff:
  signer: delegated:jasperginn@gmail.com/coordinator
  hash: 623f6de94a9bd439680dc3a31c0b3ebe9281339cfefa202f258799f2545b0335
  at: '2026-12-08T21:16:08+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the infrastructure root writes KV default/alloy/openobserve with a fixed non-empty placeholder token and ignores later changes to its data, and Alloy reads that path through a template that renders the token into a secrets/ file read by local.file with is_secret = true, restarting Alloy when it changes
  Fails when: the KV resource is missing, its placeholder is empty or looks like a real o2oi_ token, it lacks ignore_changes on data_json, the KV path is not passed into Alloy's templatefile, the token renders under local/ or into config.alloy, local.file lacks is_secret = true, or the template's change_mode is not restart
- r2: Alloy's batch processor feeds both the unchanged Tempo exporter and an otlphttp exporter to http://192.168.2.29:5080/api/default authenticated through otelcol.auth.basic with the token from Vault
  Fails when: the Tempo exporter's endpoint or settings change, the batch processor does not feed both exporters, the OpenObserve exporter's endpoint differs, it has no otelcol.auth.basic, or any token or password appears as a literal in alloy.hcl or a .tf file
- r3: the applications root mints an OpenObserve ingestion token named alloy on every apply, after waiting for 127.0.0.1:5080/healthz, creating it only when absent and patching its value into KV with vault kv patch, with no output and no token or root password on a command line
  Fails when: the mint does not run on every apply, has no bounded health wait, POSTs without first checking for an existing alloy token, writes the token through a second vault_kv_secret_v2 or any Terraform output, or puts the token or the root password in a command argument
- r4: OpenObserve's firewall entry admits port 5080 from all five Nomad client nodes (.30, .29, .46, .47, .50)
  Fails when: any of the five node addresses is missing from the openobserve firewall entry, or a port other than 5080 is opened
- r5: the knowledge bundle, C4 diagram and how-to show Alloy's second trace leg, and repo hooks and the CLI suite pass
  Fails when: kmctl check, the C4 test, the how-to skeleton test, just pre_commit or the CLI suite fail
- r6 (judgment): after both applies: a span posted to Alloy's loopback receiver on one node shows in OpenObserve and in Tempo by its trace id; the KV token gets 200 on an OTLP POST and 401 on _search; a second applications apply creates no new token; sudo ufw status on orangepi4a admits 5080 from all five nodes; and Alloy keeps shipping logs to Loki on every node
  Fails when: the span is missing from either store, the token can search, a second apply mints a second token, a node is missing from ufw, or Loki stops receiving a node's logs
