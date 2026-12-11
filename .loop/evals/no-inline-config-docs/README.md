---
type: eval
title: 'Eval: no-inline-config-docs'
description: 'Definition of done for no-inline-config-docs: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:20:54+00:00'
slug: no-inline-config-docs
signoff:
  signer: delegated:jasperginn@gmail.com/no-inline-config-docs-builder
  hash: fc2b251e21f8567ef545f8daadb39f6aa9df41c13cef98b1cdf85311098a3469
  at: '2026-12-11T11:20:54+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: no heredoc in a jobspec or .tf file under deployments/ holds a JSON or YAML document, apart from loki.hcl, tempo.hcl and grafana.hcl, which their removal tickets delete
  Fails when: a heredoc body in deployments/*/services/*.hcl or deployments/*/*.tf, once consul-template actions are removed, starts with { or a JSON [ or parses as a YAML mapping
- r2: the detector flags inline JSON and YAML, including JSON wrapped in consul-template actions, and passes env files, TOML or INI, NATS config, shell and Python bodies
  Fails when: a sample inline JSON or YAML body is not flagged, or a sample env, TOML, INI, NATS, shell or Python body is flagged
- r3: every moved native file parses as its format once consul-template actions are blanked, and services.tf loads each one either through a decode/encode round-trip or verbatim behind a decode precondition
  Fails when: a moved file does not parse, or services.tf loads one without a jsondecode/yamldecode on it
- r4: the existing per-job tests read the moved files and still pass: Bifrost router and otel plugin, Hermes provider and version, registry S3, Prometheus remote-write list and scrape jobs, otel-hostmetrics, SeaweedFS
  Fails when: any of those test modules fails
- r5: the repo gates and the CLI test suite pass
  Fails when: just pre_commit or uv run --directory cli pytest exits non-zero
- r6 (judgment): for every moved document, the old and new rendered template output, from terraform plan's before and after jobspecs rendered offline with nomad job run -output, parse to equal documents once consul-template actions are blanked, and the plan in both roots changes only the moved jobs' nomad_job resources
  Fails when: a parsed document differs, or the plan changes any other resource
- r7 (judgment): after a saved-plan apply of both roots, every re-registered job runs healthy in Nomad and Bifrost answers a chat on an existing key
  Fails when: a re-registered job's allocation is not running and healthy, or the Bifrost chat fails
