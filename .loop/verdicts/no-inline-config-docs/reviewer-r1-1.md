---
type: verdict
title: 'Verdict: no-inline-config-docs reviewer round 1'
description: 'reviewer verdict for round 1 of no-inline-config-docs: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:54:52+00:00'
slug: no-inline-config-docs
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The move itself is sound. Each moved document renders to an equal config, and the detector catches every inline document main still has. The ticket can't land as signed, though. The branch predates grafana-loki-removal, and main has since deleted a test file that eval row r4 names. That makes r4 fail on any merged tree (f1). Two non-blocking findings ask for doc fixes: stale prometheus.hcl references and missing `sources` (f2), and a wrong ticket name in the test's skip list (f3).

## Checked

- Gates: `gate_stamp no-inline-config-docs` came back green, fingerprint 04229f03…aaef2. pre_commit and cli_tests passed. r1 passed 47 tests, r2 16, r3 26, r4 379 and r5 1722.
- Equivalence: I re-ran the author's equivalence.py on apps-target.json and infra.json. bifrost, embark (credentials.json and auth.env), hermes (config.yaml and plugin.yaml), registry, registry_ui and seaweedfs (s3.json and iam.json) all show "text differs, parsed EQUAL". The haproxy parse error and the grafana creates in the infra plan come from the cluster being ahead of this branch, not from this change. The oidc roles and scopes, otel_hostmetrics and prometheus (before the quote change) do not appear in the plan.
- Rendered output: I rendered the before and after jobspecs with `nomad job run -output` and read the templates. Hermes keeps `"${GITHUB_PERSONAL_ACCESS_TOKEN}"` literal, the same as before. Embark's printf with backticks renders to an equal action. Bifrost's `&&` comes out as `&`, which is valid JSON and decodes the same in Go. Key order changes, and `1.0` becomes `1`, which unmarshals the same into a float. The heredoc forms (`<<EOF` with an indented closing marker) parse in Nomad. trimspace plus the heredoc newline leaves the trailing newline as it was.
- Prometheus quote change: single quotes around a `{{ with secret "…" }}` value render the same as the old double quotes unless a value holds a quote. check-yaml needs the change.
- Preconditions: the RE2 lazy `\{\{.*?\}\}` replacement works and is wrapped in `can(…decode)`. Each one is on the resource that uses its local.
- Detector: I ran it on main's deployments tree. It flags every original inline site and nothing new, so main added no inline document that would break after a merge. No .hcl, .tf or template files outside its glob scope (only vars/backend-config.hcl). No heredoc marker contains a digit. The r2 samples cover every case in r2's fails_when. r3 checks that each file parses and that its decode is wired into its root.
- Orphans: the variables removed from the templatefile maps (embark_host, registry_host, hermes_dashboard_public_url, consul_address, bifrost_admin_secret) are no longer used in their jobspecs. The constants and helpers left in the edited tests are all still used.
- Rules: no new .tf file. The new locals sit in services.tf and oidc.tf. Comments explain a reason or a constraint. ADR 0052 is a draft, matches the code and states the round-trip versus verbatim split.
- Main drift: `git diff e3e65266d main` shows main deleted test_grafana_openobserve_links.py and grafana.hcl, and touched oidc.tf, services.tf, test_openobserve_dashboards.py and monitoring.md.

## Findings

- f1 (blocking, eval_row r4): r4's command names tests/test_grafana_openobserve_links.py, which no longer exists on main. Once the branch takes main, pytest exits 4 and r4 is red. The implementer can't fix this alone, because the row has to be re-signed without that file. The branch also needs a rebase that resolves the oidc.tf, services.tf, test_openobserve_dashboards.py and monitoring.md conflicts. After that, re-run the gates and the equivalence check on the rebased tree.
- f2 (docs, non-blocking): nats.md:54 and observability-pipeline.md:104 still send readers to prometheus.hcl for the consul_services job and the tempo target. The concepts and docs that describe moved content do not list the new files in `sources`.
- f3 (nit): BEING_REMOVED names the wrong ticket for loki.hcl (loki-removal, not grafana-loki-removal). The grafana.hcl line should be dropped after the rebase.

## Notes

r6 and r7 still need judging at apply. Prometheus will now show a jobspec diff because of the quote change, and that diff should parse equal.
