---
type: verdict
title: 'Verdict: no-inline-config-docs plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of no-inline-config-docs: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:23:25+00:00'
slug: no-inline-config-docs
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works and both listed risks are settled by real evidence. Two things need fixing before build. First, the inventory and the detector only look at heredocs, so hand-written JSON strings in `oidc.tf` and a JSON value in embark's env file are neither moved nor excluded (p1). Second, O1's and O3's `touches` leave out most of the files and jobs the prose says change (p2).

## Checked

- R1: spike 1's stdout shows Bifrost's JSON and Hermes's and the registry's YAML decode equal after a `terraform console` round-trip, with `${GITHUB_PERSONAL_ACCESS_TOKEN}` and the registry's `version: 0.1` kept. That settles it for files with no consul-template action. The plan sends quoted-action files (otel-hostmetrics, prometheus, seaweedfs, embark) down the verbatim path, which is correct: yamlencode would escape the inner quotes.
- R2: spike 2 renders offline with NOMAD_ADDR on a closed port. A column-0 body keeps both the runtime `${...}` and the quoted action. The existing `otel-postgres.hcl` and `dash.hcl` already show the column-0 substitution pattern.
- Inventory: I dumped every heredoc in deployments/*/services/*.hcl and deployments/*/*.tf, leaving out tempo, grafana, loki and alloy. Every JSON or YAML document body is in the plan's list: bifrost config.json; hermes plugin.yaml and config.yaml; registry config.yml; registry-ui and embark credentials; seaweedfs s3.json and iam.json; prometheus.yml; otel-hostmetrics. The rest are env, TOML, INI, shell, Python, NATS, haproxy, Vault policy HCL, or a pass-through of `${var}` and secrets. I then grepped for JSON outside heredocs and found oidc.tf and embark.hcl:228 (p1). `registry.hcl:114` is a printf inside a shell script, which I see as part of the script.
- Scoping of `jsonencode` of HCL objects: this is defensible. Vault KV payloads, the storage.tf IAM policies and the `seaweedfs_iam` local in infrastructure/services.tf are HCL values that the encoder turns into JSON. No JSON text is written by hand, and `jsonencode(local.seaweedfs_iam)` (iam_members) is computed.
- Problems, goals and outcomes against the prose: the problems, goals, `kind`, `fixes` and `needs` agree with the prose. O2 needs O1 because the test fails until the moves land. O3 cannot ship alone, so support is right. `touches` do not agree (p2).

## Findings

- p1: oidc.tf lines 121, 224, 244 and 599 are hand-written escaped JSON in Terraform, and embark.hcl:228 hand-writes a JSON array inside an env file. The plan's exclusion covers `jsonencode` of HCL objects, which neither of these is. The r1 detector scans heredocs only, so it would pass while they remain. The plan should either move them or exclude them by name with a reason (the Vault identity templates are not valid JSON before Vault renders them), and the r1 scope should match. This may be a scoping call to put to the operator.
- p2: `touches` miss the new native files apart from bifrost/config.json, and the ten test modules. O3 names three of the eight re-registered jobs.

## Notes

The verbatim path says "a precondition decodes it". A raw `yamldecode` or `jsondecode` fails on valid files here: prometheus.hcl:166-167 and seaweedfs s3.json put double-quoted actions inside double-quoted scalars. So the precondition must first blank the actions with a regex `replace`, as row r3 already says. Building will settle this. It is not a plan risk.
