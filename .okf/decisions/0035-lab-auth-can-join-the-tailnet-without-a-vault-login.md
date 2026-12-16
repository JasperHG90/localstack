---
type: decision
title: "ADR 0035: Lab-auth can join the tailnet without a Vault login"
description: "An empty vault-role makes lab-auth only join the tailnet, so a caller that runs on any branch, such as kmctl's knowledge audit, reaches the edge with a service credential held in a GitHub secret."
tags: [decision]
generated:
  by: claude-opus/5.5
  at: 2026-11-29T10:30:35Z
status: stable
sources:
  - resource: ".github/actions/lab-auth/action.yml"
  - resource: "deployments/applications/services.tf"
---

# ADR 0035: Lab-auth can join the tailnet without a Vault login

## Context

kmctl's knowledge audit (`knowledge-audit.yml` in JasperHG90/kmctl) calls
Ollama Cloud directly. The operator wants it to call the lab's Bifrost
gateway, which only the tailnet reaches. The one way a workflow joins the
tailnet is the lab-auth action, and
[ADR 0027](0027-ci-reaches-the-lab-through-a-public-lab-auth-action-and-per-caller-vault-roles.md)
made its Vault login mandatory: every caller is a `var.vault_ci_callers` entry
bound on one exact `ref`. kmctl runs the audit by `workflow_dispatch` on each
pull request's own branch, so its `ref` changes every run and no such role can
match. The Tailscale identities trust only the `environment:lab` subject on
the operator's repositories ([ADR 0031](0031-the-lab-auth-action-picks-the-tailscale-identity-from-the-oidc-subject-format.md)),
not the Vault role, so the Vault login never gated who joins.

## Decision

`vault-role` is optional. Left empty, lab-auth joins the tailnet and skips the
login step, so the job gets no `VAULT_TOKEN`. kmctl's audit uses that mode and
holds its Bifrost virtual key, `kmctl-ci`, in its `AUDIT_API_KEY` GitHub
secret. The key names three Ollama models and no wildcard, so a leaked copy
reaches only those. kmctl's `lab` Environment leaves deployment branches
unrestricted, because GitHub refuses a job on a branch the Environment does
not allow.

Rejected: keep the key in Vault and give kmctl a Vault role whose `ref` and
`workflow_ref` are globs. It keeps the GitHub secret out, but every branch of
kmctl could then read whatever that role reads, with only the Environment's
branch policy left as a gate, and it breaks the exact-match rule every caller
role follows today. The operator chose the GitHub secret.

## Consequences

- A tailnet-only caller needs no change in this repository's Terraform, only
  the `lab` Environment in its own repository. Who can join is still decided
  by the Tailscale identity, and what the runner reaches by the tailnet policy:
  `192.168.2.30:443`.
- The `kmctl-ci` key is a static credential outside Vault. Rotating it means
  replacing the Terraform resource and the kmctl secret by hand.
- `docs/reference/github-actions.md` documents the mode and the kmctl caller.

## Corrections

- 2026-12-16: kmctl's audit no longer uses the `kmctl-ci` key or the
  `AUDIT_API_KEY` secret. It mints a one-hour agentgateway token as
  `kmctl-knowledge-audit`, and the release notes do so as `kmctl-release`. The
  key is gone. A caller that needs no Vault token still leaves `vault-role` empty.
