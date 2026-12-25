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

Before the maintainer gets a GitHub token, close four gaps found in the
review of pull request 23 on 2026-12-25. All are in how it writes to GitHub, and
all must land before the deploy ticket.

1. `open_change_pr` checks a list of forbidden paths. The list misses database
   roles, storage policies, the gateway's authorization rules and the decision
   records. The only paths allowed become Markdown files under `docs/`, and
   everything else becomes an issue. Job files are out too: a job's name decides
   which secrets it may read, and a job can ask for the whole node.
   `open_update_pr` is unchanged: it can only move the version in the files that
   `components.yaml` names.
2. When the branch is made but the pull request is not, every retry is refused as
   already proposed. The maintainer first asks GitHub whether the branch name has
   a pull request in any state, also when the branch is gone. If it has one, it
   refuses. If it has none and the branch exists, it leaves that branch alone,
   since a person may have pushed to it, and uses the same name with `-2`, then
   `-3`, each checked the same way. After that it refuses.
3. A merged pull request is listed as closed, and the prompt says closed means
   turned down. GitHub's list says when one was merged, so it is listed as
   merged, and the prompt says that merged means done.
4. The check for work already filed reads only the newest 100 items. It reads
   every page.

It works when a test covers each case.

## Problems

- P1: The maintainer may edit files that decide who may do what.
- P2: A pull request that failed halfway can never be opened again.
- P3: The maintainer takes merged work for refused work.
- P4: The maintainer cannot see work older than the newest 100 items, so it can file it again.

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

### O2: A retry opens the pull request that a branch is missing, without touching that branch, and refuses when there is one
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `applications/cluster-maintainer/internal/maintainer/repo.go`
- checked by: tests whose fake GitHub fails the first pull request, or already has one
- seen by: operator

### O3: Merged work is listed as merged
- kind: behaviour
- goal: G1
- fixes: P3
- needs: none
- touches: `applications/cluster-maintainer/internal/maintainer/repo.go`, `applications/cluster-maintainer/internal/maintainer/maintainer.go`
- checked by: a test with a merged and a refused pull request
- seen by: operator

### O4: Work on a later page is found
- kind: behaviour
- goal: G1
- fixes: P4
- needs: none
- touches: `applications/cluster-maintainer/internal/maintainer/repo.go`
- checked by: a test with more than 100 items
- seen by: operator

## Could invalidate this plan

- none
