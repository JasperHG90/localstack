---
type: eval
title: 'Eval: no-inline-config-docs'
description: 'Definition of done for no-inline-config-docs: 7 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:56:16+00:00'
slug: no-inline-config-docs
signoff:
  signer: delegated:jasperginn@gmail.com/no-inline-config-docs-builder
  hash: 39da0925102c8a6ab520766f9eff0c546efde5e442cd42b173d5f4a1fd8c2133
  at: '2026-12-11T11:56:16+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: no jobspec or .tf file under deployments/ holds a JSON or YAML document inline (a heredoc body, an env line's JSON value, or an escaped-JSON string literal), apart from loki.hcl, tempo.hcl and grafana.hcl, which their removal tickets delete
  Fails when: a heredoc body in deployments/*/services/*.hcl or deployments/*/*.tf, once consul-template actions are removed, starts with { or a JSON [ or parses as a YAML mapping; or a heredoc line sets a variable to a JSON object or array; or a quoted string literal starts with escaped JSON
- r2: the detector flags inline JSON and YAML, including JSON wrapped in consul-template actions, a JSON env value and an escaped-JSON string literal, and passes env files, TOML or INI, NATS config, shell and Python bodies
  Fails when: a sample inline JSON, YAML, JSON env value or escaped-JSON literal is not flagged, or a sample env, TOML, INI, NATS, shell or Python body is flagged
- r3: every moved native file parses as its format once consul-template and Vault placeholders are replaced, and its root loads it either through a decode/encode round-trip or verbatim behind a precondition that decodes it
  Fails when: a moved file does not parse, or its root loads it without a jsondecode/yamldecode on it
- r4: the existing per-job tests read the moved files and still pass: Bifrost router and otel plugin, Hermes provider and version, registry S3, Prometheus remote-write list and scrape jobs, otel-hostmetrics, SeaweedFS
  Fails when: any of those test modules fails
- r5: the repo gates and the CLI test suite pass
  Fails when: just pre_commit or uv run --directory cli pytest exits non-zero
- r6 (judgment): for every moved document, the old and new rendered output (terraform plan's before and after jobspecs rendered offline with nomad job run -output, or the before and after attribute) parse to equal documents once consul-template actions are blanked; the plan changes the nomad_job resources of bifrost, hermes, registry, registry-ui and embark and seaweedfs, may change those of prometheus and otel-hostmetrics, and changes no other resource
  Fails when: a parsed document differs, or the plan changes a resource outside those eight nomad_job resources
- r7 (judgment): after a saved-plan apply of both roots, every re-registered job runs healthy in Nomad and Bifrost answers a chat on an existing key
  Fails when: a re-registered job's allocation is not running and healthy, or the Bifrost chat fails
