---
type: plan
title: 'Plan: tf-validate-offline'
description: Let scripts/tf_validate.sh validate a fresh checkout without reaching the Terraform registry.
slug: tf-validate-offline
schema_version: '2.0'
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T10:16:13+00:00'
---

# tf-validate-offline

Relayed from: two red lands of openobserve-bifrost-llm on 2026-12-11.

## Intent

`ticket_land` stamps the merged tree in a fresh worktree with no
`.terraform`, so `scripts/tf_validate.sh` runs `terraform init` and
downloads every provider. On 2026-12-11 two lands of
openobserve-bifrost-llm went red on registry timeouts
(registry.terraform.io version lists, then a GitHub release-asset fetch for
airhelp-osp/bifrost) while the code was green. Ten minutes later the
registry answered in 0.2 s.

A test with `TF_PLUGIN_CACHE_DIR` set showed init still asks the registry
for each provider's version list, so a cache alone removes the downloads
but not the network. `-plugin-dir` removes it.

The change: when a root has no `.terraform/`, the script first runs
`init -backend=false -plugin-dir=<plugins>`, which reads providers only from
that directory and never contacts the registry. `<plugins>` is
`${XDG_CACHE_HOME:-$HOME/.cache}/tf-validate/plugins`, outside every
worktree, so all worktrees share it, and only this script writes it. When
that init fails (a provider or version is not there yet), the script removes
the `.terraform/` it left and fills the directory: it runs today's networked
init with `TF_PLUGIN_CACHE_DIR` pointed at a new staging directory beside
`<plugins>`, renames each complete provider platform directory from staging
into `<plugins>` (keeping an entry already there), deletes staging and
`.terraform/`, and runs the `-plugin-dir` init again. If either step fails,
it removes `.terraform/` and staging and exits non-zero, as today. Staging
directories older than a day, left by a killed run, are deleted at start.
Entries in `<plugins>` are never removed or replaced: init links
`.terraform/providers` to them, so other worktrees still use them.
A root that already has `.terraform/` is validated without init, as today.

The rename is what keeps the shared directory whole. A fill cut off by the
gate timeout, or two stamps filling at once, can only leave a staging
directory, never a partial entry in `<plugins>`. That matters most in a
fresh worktree: with no lock file, nothing checks cached bytes, and a
partial entry would pass init and fail validate on every later run
(plan round 1, finding p1).

Lock files: `deployments/.gitignore` drops `.terraform.lock.hcl`, so the
primary checkout has one per root and a fresh worktree has none. Where a
lock file exists, `-plugin-dir` installs only the versions it pins and
checks their hashes (spike:tf-validate-offline/1). Where none exists,
init picks the newest cached version that meets the `providers.tf`
constraints, as it picks the newest registry version today. Copying the
primary's lock files into worktrees was considered and rejected: a ticket
that raises a provider constraint would then fail validation against the
primary's stale lock at land, until the operator upgraded the primary.

The tests extend `cli/tests/test_tf_validate.py`. The stub tests pin the
call order: one `-plugin-dir` init when it succeeds, then a networked init
into a staging directory when it fails, with the staged entry renamed into
the shared directory, and nothing shared when the networked init fails. One test runs real
`terraform` (skipped when it is not on PATH, as
`cli/tests/test_lab_auth_action.py` does) with the network cut through a
dead proxy, against a fake provider in a temporary plugin directory and a lock file
pinning 1.0.0 while 1.1.0 is also cached: the script installs 1.0.0, and
exits non-zero when the cached 1.0.0 bytes no longer match the lock.

Outcome: once the providers are cached, `scripts/tf_validate.sh` on a fresh
checkout validates both roots with the registry unreachable, and a lock
file's version and hash pins still hold. The gates pass.

## Problems

- P1: A registry outage turns the pre_commit gate red on a correct tree, because every fresh checkout downloads its providers from the registry

## Goals

- G1: tf_validate.sh validates both roots with no network once the providers are cached, still installing only the versions and hashes a root's lock file pins

## Outcomes

### O1: A fresh root inits from the shared plugin cache, and falls back to one networked init that fills it
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `scripts/tf_validate.sh`, `cli/tests/test_tf_validate.py`, `.okf/components/terraform-roots.md`
- checked by: stub tests of the call order, cleanup and staged fill, and a real-terraform test with the network cut that shows the lock's pinned version installed and a hash mismatch refused
- seen by: operator

## Could invalidate this plan

- R1: `-plugin-dir` might ignore the lock file, or still reach the network. Settled by spike:tf-validate-offline/1: offline, it installs the pinned version over a newer cached one, and refuses a missing pinned version or changed bytes.
- R2: A cache filled by `TF_PLUGIN_CACHE_DIR` might not be a valid `-plugin-dir` for the real roots. Settled by spike:tf-validate-offline/2: both roots init offline from it with exactly their lock's versions, and neither lock file changes.
- R3: An entry in the shared directory whose bytes differ from a lock file could be validated against. Settled by spike:tf-validate-offline/3: where a lock exists, the `-plugin-dir` init refuses it. The script never replaces an entry, so such an entry would stay red until removed by hand, but only whole renames of verified downloads write the directory (spike:tf-validate-offline/5).
- R4: A fresh worktree has no lock file, and the networked init might then skip the cache. Settled by spike:tf-validate-offline/4: it still fills the cache, and the next lock-less init passes offline.
- R5: With no lock file, nothing checks cached bytes, so a fill cut off mid-way or two fills at once could leave a partial entry that passes init and fails validate on every later run. Settled by spike:tf-validate-offline/5: fills stage privately and rename whole platform directories into the shared one, a failed fill leaves nothing shared, and a lock-less root inits offline from the result.
