---
type: verdict
title: 'Verdict: kmctl-ci-bifrost plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of kmctl-ci-bifrost: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-11-29T10:25:45+00:00'
slug: kmctl-ci-bifrost
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

The approach holds. A narrowly scoped virtual key and an optional Vault login
in lab-auth are the right shape. Skipping the login does not widen who joins
the tailnet, because the Tailscale identity step runs before the login and
trusts only `environment:lab`. One unlisted risk could still leave the key
unable to serve two of its three models (p1), and spike evidence would settle
it. A second gap is the kmctl `lab` environment: the plan depends on it, but no
outcome covers it, and its branch policy would decide whether the PR-branch
dispatch works at all (p2). Neither needs a rethink, so the verdict is fail,
not reject.

## Checked

- `.github/actions/lab-auth/action.yml`: the tailscale-identity and
  tailscale steps do not depend on `vault-role`. The login step is the only one
  that reads it, so an `if:` on that step is enough. The only output that
  becomes empty is `vault-token`.
- ADR 0031 and spike:lab-auth-immutable-subject/1: the immutable-subject
  identity admits only `:environment:lab`. kmctl was created on 2026-10-15, so
  it gets the immutable subject, and the action's subject check picks the
  right client ID for it.
- ADR 0027 and `docs/reference/github-actions.md:102`: `tag:ci` may reach
  192.168.2.30:443 only. `haproxy.hcl` routes the `bifrost.lab` host to
  192.168.2.50:8080 with no proxy auth, and Bifrost enforces virtual keys on
  inference. The same frontend served OpenViking in the reach spike.
- `bifrost.hcl` routing rules: `not-router-passthrough` matches every key not
  named `router`, so `kmctl-ci` passes through without a classifier call.
- `services.tf` keys: a single `ollama` provider config meets the alphabetical
  rule. The router key is the model for an explicit allowlist with no Vault
  write.
- kmctl `knowledge-audit.yml` on `pr-reread-only`: it is workflow_dispatch on
  the PR branch, refuses forks, uses an OpenAI-compatible `--base-url`, and
  keeps the key in `AUDIT_API_KEY`. That matches the plan's premise.
- `cli/tests/test_lab_auth_action.py:177` currently asserts
  `required is True`. O2 touches that file.
- 2.0 facts: P1/O1 and P2/O2 match the prose. Both outcomes can ship alone,
  and `needs: none` is right for both. The `lab` environment is the gap
  (p2).

## Findings

- p1: Bifrost's catalog may not list gemma4:31b or inkling-2-small. That
  risk is unlisted and should be settled by a spike, not by building.
- p2: the kmctl `lab` environment and its branch policy are in the prose but
  in no outcome.

## Notes

ADR 0027 records that lab-auth always logs in to Vault. Making the login
optional changes that decision, so the build should add a new decision record
under the project's kmctl duties. That is not a plan risk. The kmctl call
will also need the `ollama/` model prefix through Bifrost. That edit belongs
to kmctl's pull request, and the docs snippet should show it.
