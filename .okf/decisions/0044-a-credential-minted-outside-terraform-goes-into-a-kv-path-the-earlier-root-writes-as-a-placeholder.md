---
type: decision
title: "ADR 0044: A credential minted outside Terraform goes into a KV path the earlier root writes as a placeholder"
description: "The infrastructure root writes the KV path with a placeholder; an applications-root provisioner mints the credential and pipes it in, out of state and argv."
tags: [decision]
generated:
  by: process:kmctl/1.2.0
  at: 2026-12-08T21:39:54Z
status: stable
sources:
  - resource: "deployments/infrastructure/secrets.tf"
  - resource: "deployments/applications/secrets.tf"
  - resource: "scripts/openobserve_mint_ingest_token.sh"
related:
  - /decisions/0043-retire-mlflow-openobserve-becomes-the-trace-store.md
verified:
  - by: human:JasperHG90
    at: 2026-12-11T12:35:20Z
---

# ADR 0044: A credential minted outside Terraform goes into a KV path the earlier root writes as a placeholder

<!-- Write for a teammate who has a few minutes. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Aim for 500 words in the body and keep it as short as the decision allows; keep the description to 25. kmctl check warns past those, and again past 700 and 40. Put further detail in a linked prototype or the pull request. List the ADRs, proposals and prototypes this record relates to in the front matter's related, one path from .okf/ each, such as /decisions/0012-slug.md. -->

## Context

Alloy, an infrastructure job, needs an OpenObserve ingestion token. Only
OpenObserve can mint one, and OpenObserve is an applications job, applied
after the infrastructure root. OpenObserve's API is the only way to create
the token, so no Terraform resource can hold it. Alloy reads secrets from
Vault, and a Nomad template blocks while its KV path is missing, which would
stop log shipping on every node (`openobserve-alloy-traces`).

### Who this affects

The operator, who applies both roots, and anyone adding a job whose
credential a later-applied service mints.

## Decision

The root that runs the consumer writes the KV path once, with a fixed
non-empty placeholder, `ignore_changes = [data_json]` and
`disable_read = true`. The root that runs the minting service has a
`terraform_data` with a `timestamp()` trigger whose provisioner mints the
credential if it is absent and pipes it into `vault kv patch ... key=-`.
This keeps the apply order, never blocks the consumer's template, and keeps
the value out of state, output and command lines.

We rejected a second `vault_kv_secret_v2` for the same path in the later
root, because two resources would fight over one secret and the value would
be in state. We rejected `data_json_wo`, because the value still comes from
outside Terraform. We rejected Nomad Variables, because every other job
secret is in Vault.

- The earlier root **MUST** own the KV resource, and the later root **MUST
  NOT** declare a second resource for the same path.
- The placeholder **MUST** be non-empty and **MUST NOT** look like a real
  credential.
- The KV resource **MUST** set `ignore_changes = [data_json]` and
  `disable_read = true`.
- The provisioner **MUST** be idempotent, **MUST** wait for the minting
  service with a bounded retry, and **MUST** pass secrets only on stdin.
- The provisioner **SHOULD** live in a script under `scripts/` with a test
  that runs it against stand-ins.

## Consequences

### What becomes easier

- An infrastructure job can use a credential an application mints.
- A wiped or rebuilt minting service heals on the next apply, because the
  provisioner runs every time.

### What becomes harder

- Every applications apply runs the provisioner, which costs an SSH round
  trip and shows as a replacement in every plan.
- Terraform cannot show drift in the secret: it neither reads nor compares it.

### Risks we accept

- Until the later root applies, the consumer holds the placeholder and that
  one feature fails, in Alloy's case with a 401 on the OpenObserve leg.
- The consumer now needs Vault to start. A sealed Vault stops Alloy, and so
  log shipping, until it is unsealed.

## Revisit when

- Terraform or the Vault provider can take a value from an external program
  without putting it in state.
- A second credential would follow this shape: check the rules still fit
  both before copying it.
