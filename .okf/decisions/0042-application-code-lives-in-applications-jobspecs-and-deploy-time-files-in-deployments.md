---
type: decision
title: "ADR 0042: Application code lives in applications, jobspecs and deploy-time files in deployments"
description: "Each app's source, tests, Dockerfile, README and justfile live in applications/<app>/; jobspecs and files Terraform reads stay in deployments/."
tags: [decision]
generated:
  by: process:kmctl/1.0.0
  at: 2026-12-05T20:48:15Z
status: stable
sources:
  - resource: "applications/"
  - resource: "deployments/applications/services/"
verified:
  - by: human:JasperHG90
    at: 2026-12-06T07:11:44Z
---

# ADR 0042: Application code lives in applications, jobspecs and deploy-time files in deployments

<!-- Write for a teammate who has 30 seconds. Use short words and the active voice. Use a plain word where one works, not jargon. Do not hedge. Put one idea in each sentence. The title is the decision as a sentence. Keep the body to 200 words and the description to 25: kmctl check warns past those, and again past 400 and 40. Put detail in a linked prototype or the pull request. -->

## Context

App source sat in `deployments/applications/services/<app>/`, mixed with the
jobspecs and the files Terraform reads. `applications/ov-sync-consumer/` already
kept its code apart, with its own README and justfile.

## Decision

We chose to keep each app's source, tests, Dockerfile, README and justfile in
`applications/<app>/` over keeping them beside the jobspec, because a person
building an image and a person changing a deploy want different folders. The
jobspec and every file Terraform reads at apply time (`file()`,
`templatefile()`, `fileset()`) stay in `deployments/`.
Also rejected: moving the apply-time files too, because the operator wants
everything a deploy reads in the Terraform root.

## Consequences

- An app's justfile reads its image tag from `deployments/applications/services.tf` by a relative path.
- Tests that read an apply-time file, such as dash's `tiles.json`, point back into `deployments/`.
- A new app starts in `applications/<app>/`.

<!-- When this record replaces another, the supersede tool adds a last ## Supersedes section; do not write it by hand. Once the record is accepted, a stale fact gets a dated line under ## Corrections: - YYYY-MM-DD: <fact>. -->
