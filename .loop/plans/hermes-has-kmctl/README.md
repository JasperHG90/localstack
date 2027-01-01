---
type: plan
title: 'Plan: hermes-has-kmctl'
description: "Hermes can use kmctl 1.5.0 on the repositories in its sandbox: the command, its tools in Telegram and its two skills."
slug: hermes-has-kmctl
schema_version: '2.0'
epic: hermes-macbook
depends_on: [hermes-runs-the-loop]
tags:
- plan
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T21:42:59+00:00'
---

# hermes-has-kmctl

Relayed from: none

## Intent

kmctl 1.5.0 can be installed in Hermes. The operator wants Hermes to have it, and the command in the sandbox's image.
It works when the image has kmctl 1.5.0, Hermes in Telegram has kmctl's tools on the clones in the sandbox, and
every chat can load kmctl's skills `decision-gaps` and `write-docs`.

kmctl's own guide installs everything on the machine Hermes runs on. Our clones are in the sandbox, so:

- The image `hermes-runtime` installs kmctl from the commit of v1.5.0, as root, beside loopctl. Its repository is
  public, so the build fetches it by commit.
- The server `kmctl` runs in the sandbox over the same ssh settings as the server `loopctl`, and is in the toolsets of
  Telegram only. Each tool takes the repository's absolute path.
- The role `macos_hermes` fetches the same commit as one more entry of its list of sources. The `config` task links
  the plugin's folder into Hermes's plugins and stops when it is missing, as it does for the loop plugin. The
  profiles for triage and for building an issue do not get it.
- The plugin's briefing looks for `.okf/` on the machine Hermes runs on, so it never finds our clones and stays
  silent. SOUL.md tells Hermes to run `kmctl briefing` in a clone that has `.okf/` instead.

The image tag stays 0.1.6: no image with that tag was pushed, and one build will hold loopctl and kmctl.

Left out: okf's own server, which needs an entry for each repository, and okf's skills. Without them Hermes reads the
files in `.okf/`. This repository's own pin of kmctl stays at 1.2.0.

## Problems

- P1: Hermes has no kmctl, so it cannot brief itself on a repository's knowledge or write a decision record with the tool.

## Goals

- G1: Hermes uses kmctl 1.5.0 on the clones in its sandbox.

## Outcomes

### O1: Hermes has kmctl's command, tools and skills
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/hermes-runtime/Dockerfile`, `bootstrap/roles/macos_hermes/defaults/main.yml`, `deployments/applications/services/hermes.hcl`, `deployments/applications/services/hermes/config.yaml`, `deployments/applications/services/hermes/SOUL.md`, `.okf/components/hermes.md`
- checked by: tests on the rendered job, config, role and image recipe, and a local build of the image
- seen by: operator

## Could invalidate this plan

- none
