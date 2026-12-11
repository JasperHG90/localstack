---
type: decision
title: "ADR 0056: A JSON or YAML document lives in its own file, loaded and decoded by Terraform"
description: "Every JSON or YAML document a job or Vault reads is a native file that Terraform loads and decodes, never inline."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-11T11:37:56Z
status: stable
sources:
  - resource: "deployments/applications/services.tf"
  - resource: "deployments/infrastructure/services.tf"
  - resource: "deployments/infrastructure/oidc.tf"
  - resource: "cli/tests/test_no_inline_config_docs.py"
related:
  - /decisions/0042-application-code-lives-in-applications-jobspecs-and-deploy-time-files-in-deployments.md
  - /decisions/0046-openobserve-dashboards-are-json-files-in-git-pushed-on-every-apply.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:26Z
---

# ADR 0056: A JSON or YAML document lives in its own file, loaded and decoded by Terraform

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

Bifrost's `config.json`, Hermes's `config.yaml`, Prometheus's
`prometheus.yml` and seven more documents were written inside jobspec
heredocs, and three Vault claim templates were escaped JSON strings in
`oidc.tf`. Terraform never parsed them, so a typo reached the service. The
operator asked on
2026-12-11 for no inline JSON or YAML in Terraform. ADR 0042 already says files
Terraform reads live in `deployments/`; it did not say a document may not be
inline. OpenViking's `ov.conf.json` already worked the new way.

### Who this affects

Anyone who changes a job's configuration or a Vault identity template, and
the operator who applies it.

## Decision

Each JSON or YAML document a job or Vault reads is a file in its native format,
in a folder named after the job beside its jobspec (or beside the `.tf` that
uses it), which the root loads with `file()` or `templatefile()` and decodes.
A malformed document then fails `terraform plan`. We rejected leaving them
inline, which parses nothing. We also
rejected round-tripping every file, because the encoders escape the quotes
inside consul-template actions such as `{{ with secret "..." }}`, and
consul-template then cannot parse them.

- A document **MUST NOT** be written inline in a jobspec or `.tf` file: not as
  a heredoc body, a variable's JSON value in an env file, or an escaped-JSON
  string. `cli/tests/test_no_inline_config_docs.py` fails on each.
- A file with no action that quotes its arguments **MUST** load through
  `jsonencode(jsondecode(...))` or `yamlencode(yamldecode(...))`.
- Any other file **MUST** load verbatim into a local that a `precondition`
  decodes with every `{{ ... }}` replaced, as `local.prometheus_yml` does.
- A consul-template `{{ with secret }}` that wraps a whole document **SHOULD**
  stay in the jobspec, so the file's actions sit inside string values and the
  file round-trips.
- `jsonencode` of an HCL object, such as a Vault KV payload or an IAM policy,
  **MAY** stay in a `.tf` file: nobody writes that JSON by hand.

## Consequences

### What becomes easier

- An editor, a linter and a reviewer see real JSON or YAML.
- A broken document fails plan, or the test, before it reaches a job.

### What becomes harder

- A JSON file has no comments, so its notes sit in the jobspec or `.tf` next
  to where it is used.
- A round-tripped document reaches the job compacted and re-ordered, so the
  deployed copy no longer looks like the file.

### Risks we accept

- The test finds inline documents by shape. A document in a form it does not
  know, such as a JSON value passed as a jobspec variable literal, can slip
  past it.

## Revisit when

- A config format arrives that Terraform cannot decode, such as TOML or an
  application's own syntax, and the same rule is wanted for it.
- consul-template or Nomad gains a way to read a document file directly.

<!-- When this record replaces another, the supersede tool adds a last ## Supersedes section; do not write it by hand. Once the record is accepted, a stale fact gets a dated line under ## Corrections: - YYYY-MM-DD: <fact>. -->
