---
type: verdict
title: 'Verdict: tf-validate-offline plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of tf-validate-offline: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T17:43:54+00:00'
slug: tf-validate-offline
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach works for a root that has a lock file. Spikes 1 to 4 show that `-plugin-dir` stays offline, honors the lock's version and hash pins, and can use a cache that `TF_PLUGIN_CACHE_DIR` filled. One risk is still open, and it sits on the path the ticket targets. A land worktree has no lock file, and without one nothing checks cached bytes. A broken cache entry then makes validate fail, never init, so the plan's fallback never runs and the shared cache stays broken. The plan needs a recovery for that case before it goes ahead.

## Checked

- I read the plan, its empty eval, `scripts/tf_validate.sh`, `cli/tests/test_tf_validate.py`, `scripts/pre_commit.sh`, `scripts/seed_worktree.sh`, `deployments/.gitignore`, the CI terraform step and `.loop/config.toml`.
- I read spikes 1 to 4: the READMEs and spike 3's script. Spikes 1 and 2 settle R1 and R2. Spike 4 settles R4 as it is stated: a lock-less networked init fills the cache. Spike 3 makes its offline init refuse the truncated binary only because `corrupt_cache.sh` keeps the lock file in place.
- I reran spike 3's setup on Terraform 1.16.5 under `$HOME/.cache` and deleted the lock file after the fill. Then I cut the cached `terraform-provider-null` binary to 1000 bytes and ran `init -backend=false -plugin-dir=<cache>` with the network cut. The init exited 0 and installed the 1000-byte binary. `terraform validate` then exited 1. I removed the scratch directory afterwards.
- CI starts with an empty cache each run. There the offline init fails and the networked fallback runs, the same as today.
- Problems, Goals and Outcomes match the prose. O1 is one behaviour that can ship alone, it fixes P1, and its touches cover the script, the tests and the component page.

## Findings

- p1: R3 says a cache entry broken by two concurrent fills "never validates against wrong bytes". That holds only when a lock file is present, and spike 3 kept one. The Intent says fresh worktrees, including the temporary worktree ticket_land stamps in, have no lock file. In that case the offline init installs whatever bytes the cache holds, and the failure shows up in validate. Two things can leave a partial entry in the shared cache: a fill interrupted mid-extract (for example by the gate's 1800 s timeout killing the run) or two stamps filling at once. After that, every lock-less run fails validate with no networked retry, so the gate stays red on correct trees until someone clears the cache by hand. The revised plan needs a recovery for this case and a spike or test that shows it heals. Two options: run the networked fallback when validate fails after an offline init, or check the cached entry before trusting it.

## Notes

Not findings: CI's first offline init against a missing cache directory should fail cleanly and fall back, which building will confirm. Lock-less worktrees now pick the newest cached version rather than the newest registry version, and the plan already states this.
