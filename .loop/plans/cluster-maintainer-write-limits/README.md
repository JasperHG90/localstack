---
type: plan
title: 'Plan: cluster-maintainer-write-limits'
description: Restrict what the repository maintainer may edit, and fix its retry and merged pull request handling.
slug: cluster-maintainer-write-limits
schema_version: '2.0'
epic: cluster-maintainer
depends_on:
- cluster-maintainer-split
- cluster-maintainer-local-run
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-25T11:04:39+00:00'
---

# cluster-maintainer-write-limits

## Intent

Before the maintainer gets a GitHub token, close three gaps found in the
review of pull request 23 on 2026-12-25. All three are in how it writes to
GitHub, and all three must land before the deploy ticket.

1. `open_change_pr` checks a list of forbidden paths. The list misses database
   roles, storage policies, the gateway's authorization rules and the decision
   records. It becomes a list of allowed paths: Markdown under `docs/`, and the
   job files `alloy.hcl`, `nats.hcl`, `node-exporter.hcl`, `prometheus.hcl` and
   `restore-s3.hcl`, which hold no rule about who may do what. Everything else
   becomes an issue. `open_update_pr` is unchanged: it can only move the version
   in the files that `components.yaml` names.
2. When the branch is made but the pull request is not, every retry is refused as
   already proposed. The maintainer asks GitHub whether the branch has a pull
   request in any state. If it has none, it moves the branch to the new commit
   and opens the pull request.
3. A merged pull request is listed as closed, and the prompt says closed means
   turned down. GitHub's list says when one was merged, so it is listed as
   merged. The check for work already filed reads every page, not the newest
   100 items.

It works when a test covers each case.

## Problems

- P1: The maintainer may edit files that decide who may do what.
- P2: A pull request that failed halfway can never be opened again.
- P3: The maintainer takes merged work for refused work, and cannot see work older than the newest 100 items.

## Goals

- G1: The maintainer can be given a GitHub token without risking access rules, lost updates or repeated issues.

## Outcomes

### O1: A free edit outside the allowed paths is refused, and the agent is told to file an issue
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/maintainer/maintainer.go`
- checked by: a test that tries real paths of each kind, allowed and refused
- seen by: operator

### O2: A retry opens the pull request that is missing from a branch, and refuses when there is one
- kind: support
- goal: G1
- fixes: P2
- needs: none
- touches: `applications/cluster-maintainer/internal/maintainer/repo.go`
- checked by: a test whose fake GitHub fails the first pull request
- seen by: operator

### O3: Merged work is listed as merged, and work on a later page is found
- kind: support
- goal: G1
- fixes: P3
- needs: none
- touches: `applications/cluster-maintainer/internal/maintainer/repo.go`, `applications/cluster-maintainer/internal/maintainer/maintainer.go`
- checked by: a test with a merged pull request and more than 100 items
- seen by: operator

## Could invalidate this plan

- none
