---
type: plan
title: 'Plan: no-inline-config-docs'
description: Move every JSON or YAML document written inline in a jobspec Terraform renders into its own file, loaded and checked by Terraform, and add a test that refuses new ones.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:18:37+00:00'
slug: no-inline-config-docs
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# no-inline-config-docs

Relayed from: none

## Intent

The operator (2026-12-11): "I still see inline json in bifrost. In general, I
don't want to see inline json in Terraform (or inline YAML). These should be
saved in their native format, then loaded / parsed in Terraform."

Today these jobspecs carry a JSON or YAML document in a template heredoc:

- `deployments/applications/services/bifrost.hcl`: Bifrost's `config.json`.
- `deployments/applications/services/hermes.hcl`: `config.yaml` and the
  provider's `plugin.yaml`.
- `deployments/applications/services/registry.hcl`: the registry's
  `config.yml`.
- `deployments/applications/services/registry-ui.hcl` and
  `deployments/applications/services/embark.hcl`: a one-line JSON credentials
  file each, filled by consul-template.
- `deployments/infrastructure/services/seaweedfs.hcl`: `s3.json` and the
  `{"sts":...}` half of `iam.json`.
- `deployments/infrastructure/services/prometheus.hcl`: `prometheus.yml`.
- `deployments/infrastructure/services/otel-hostmetrics.hcl`: the collector's
  `config.yaml`.

Each moves to a native file in a folder named after the job, beside the
jobspec (for example `new:deployments/applications/services/bifrost/config.json`),
the place ADR 0042 gives files Terraform reads. `services.tf` in each root
loads it with `file()` or `templatefile()` and passes it into the jobspec as a
template variable, as `local.openviking_ov_conf` and `local.dash_tiles_json`
already do. A file with no consul-template action is round-tripped through
`jsondecode`/`jsonencode` or `yamldecode`/`yamlencode`, so a malformed file
fails `terraform plan`. A file whose consul-template actions quote their
arguments (`{{ with secret "..." }}`, `{{ env "..." }}`) cannot be
round-tripped, because the encoder escapes those quotes and consul-template
then fails to parse them; Terraform loads it verbatim and a `precondition`
decodes it, so a malformed file still fails plan. Comments that explained a
JSON document move into the jobspec beside the template. YAML keeps its
comments in the file.

Out of scope: `loki.hcl`, `tempo.hcl` and `grafana.hcl`, which tickets
`grafana-loki-removal` and `tempo-removal` are deleting; `alloy.hcl` and
`nats.hcl`, whose configs are Alloy and NATS syntax, not JSON or YAML; Vault
and Nomad policy HCL; and `jsonencode` of an HCL object in a `.tf` file (Vault
KV payloads, the S3 IAM policies in `deployments/applications/storage.tf`),
which writes no JSON text by hand.

`new:cli/tests/test_no_inline_config_docs.py` fails when a heredoc in a
jobspec or `.tf` file under `deployments/` holds a JSON or YAML document, with
the three jobs above allowed by name until their tickets land. The tests that
read the old heredocs (`cli/tests/test_bifrost_router.py`,
`cli/tests/test_bifrost_otel.py`, `cli/tests/test_hermes_bifrost_session.py`,
`cli/tests/test_hermes_version.py`, `cli/tests/test_registry_s3.py`,
`cli/tests/test_openobserve.py`, `cli/tests/test_openobserve_dashboards.py`,
`cli/tests/test_grafana_openobserve_links.py`,
`cli/tests/test_otel_hostmetrics.py`, `cli/tests/test_seaweedfs_jobspec.py`)
read the new files instead. A decision record states the convention, since
ADR 0042 says where such files live but not that a document may not be inline.

Outcome: the test passes with no inline document left, `terraform plan` in
both roots changes only the `nomad_job` resources of the moved jobs, parsing
each job's old and new template output gives equal documents, and after the
apply every re-registered job is healthy (Bifrost answers a chat on an
existing key).

## Problems

- P1: Bifrost, Hermes, the registry, registry-ui, embark, SeaweedFS, Prometheus and otel-hostmetrics jobspecs carry JSON or YAML documents inline, so they are not in their native format and Terraform never parses them.
- P2: Nothing stops a new jobspec or `.tf` file from writing a JSON or YAML document inline, and no record states the convention.

## Goals

- G1: Every JSON or YAML document a job reads is a native file Terraform loads and parses, with the deployed configuration unchanged in meaning.
- G2: A new inline document fails the gates, and the convention is written down.

## Outcomes

### O1: Each inline document is a native file loaded and checked in services.tf
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/infrastructure/services.tf`, `deployments/applications/services/bifrost.hcl`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/registry.hcl`, `deployments/applications/services/registry-ui.hcl`, `deployments/applications/services/embark.hcl`, `deployments/infrastructure/services/seaweedfs.hcl`, `deployments/infrastructure/services/prometheus.hcl`, `deployments/infrastructure/services/otel-hostmetrics.hcl`, `new:deployments/applications/services/bifrost/config.json`
- checked by: the updated per-job tests in cli/tests reading the new files, terraform plan in both roots touching only the moved jobs, and a scratch comparison that parses each job's old and new template output
- seen by: operator

### O2: A test refuses inline JSON or YAML, and a decision record states the rule
- kind: support
- goal: G2
- fixes: P2
- needs: O1
- touches: `new:cli/tests/test_no_inline_config_docs.py`, `.okf/decisions/`
- checked by: cli/tests/test_no_inline_config_docs.py, including a case that feeds it an inline document and expects a failure
- seen by: calling code

### O3: The applied jobs run the moved configs and stay healthy
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `nomad_job.bifrost`, `nomad_job.hermes`, `nomad_job.seaweedfs`
- checked by: a saved-plan apply of both roots, each re-registered job's allocation running and healthy in Nomad, and a chat through Bifrost on an existing key
- seen by: operator

## Could invalidate this plan

- R1: The round-trip through Terraform's encoders could change what a config means (YAML `off`, `0.1`, `$${...}`, floats), which would make the move unsafe. Settled by spike:no-inline-config-docs/1: Bifrost's JSON and Hermes's and the registry's YAML decode equal after the round-trip, and `${GITHUB_PERSONAL_ACCESS_TOKEN}` survives.
- R2: Nomad's jobspec parser could treat a document passed in as a template variable differently from the same text written inline (the `${...}` it leaves for runtime, consul-template quotes), so the equivalence proof needs an offline render. Settled by spike:no-inline-config-docs/2: `nomad job run -output` renders a jobspec offline and keeps both in the template's EmbeddedTmpl.
