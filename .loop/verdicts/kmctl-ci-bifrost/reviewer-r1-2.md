---
type: verdict
title: 'Verdict: kmctl-ci-bifrost reviewer round 1'
description: 'reviewer verdict for round 1 of kmctl-ci-bifrost: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-29T10:38:14+00:00'
slug: kmctl-ci-bifrost
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The Terraform key and the optional vault-role are correct and well tested.
The tailnet-only mode does not widen who can join: the Tailscale federated
identity trusts the `environment:lab` subject. The Vault login only ran after
the join, so it never gated the join (ADR 0031, and the action's step order).
Three non-blocking findings. The kmctl snippet in the reference page cannot
run as written. kmctl's `lab` Environment, which the plan said the build
would create, does not exist yet. And one docs row is now out of date.

## Checked

- Gates: `loopctl gate stamp` from the worktree returned `pass gate
  pre_commit`, `pass gate cli_tests`, `pass eval-row r1`, `pass eval-row r2`,
  `stamp green: ac6d3d77...`. `kmctl check` passed: "all checks passed".
- r1: `cli/tests/test_bifrost_virtual_keys.py` finds the `kmctl_ci` block. It
  asserts the name. It asserts exactly one `{ provider = ... }` config, with
  provider ollama, the exact three-model list (so `"*"` or an extra model
  fails), `key_ids = ["*"]`, and the `null_resource.bifrost_ready` dependency.
  That covers every clause of fails_when. The resource in `services.tf`
  matches the router key's shape, and its models are sorted.
- r2: `test_lab_auth_action.py` asserts `required` is false, the default is
  empty, `login.if == "inputs.vault-role != ''"`, and that login is the only
  step with an `if`. So making the identity or join step conditional fails
  the test.
- r3 (judgment): nothing in the diff blocks it. The key names only the three
  models, R1's spike showed all three in the catalog, and a fourth model is
  not in allowed_models. It still needs f2 fixed and kmctl's workflow changed.
- Widening access: the identity and join steps don't depend on vault-role,
  and that was true before this change, so any `environment:lab` job on an
  operator repo could already join. The real widening is that every kmctl
  branch can now join `tag:ci`. ADR 0035 records that, and the plan chose it.
  The tailnet policy still limits `tag:ci` to `192.168.2.30:443`.
- Downstream with no VAULT_TOKEN: the `vault-token` output resolves to empty.
  openviking-sync stops with a clear `VAULT_TOKEN is not set` error. Every
  in-repo caller (lab-auth-check, openviking-sync, the docs examples, the
  onboard-repo skill) still passes vault-role. `test_check_workflow_logs_in_with_its_caller_role`
  reads only the check workflow.
- Docs on vault-role: grepped the repo. The input table, the action
  description, the README and ADR 0035 all agree it is optional. Older ADRs
  and plans are left as written. ADR 0035 is the new record.
- kmctl snippet: compared it with `knowledge-audit.yml` and `action/agent.py`
  on `pr-reread-only`. `--base-url`, `--api-key-env AUDIT_API_KEY` and the
  `ollama/` model prefix are right: `build_model` passes the name through to
  an OpenAI-compatible client, and Bifrost names models as provider/model, as
  `docs/reference/openviking.md` shows. See f1 for what is missing.
- Repo rules: no new .tf file, the comment says why the key is not in Vault,
  the summary was updated, and the log line was written by kmctl.

## Findings

- f1: Either show only what changes in kmctl's audit job (add `environment:
  lab`, `id-token: write`, and the lab-auth step before "Run the agent";
  change `--model` and `--base-url`) and say the rest of the job stays as it
  is, or give the full command with `--base`, checkout and setup-uv. As it
  stands, a reader who copies it gets an argparse error.
- f2: Run `gh api -X PUT repos/JasperHG90/kmctl/environments/lab` with no
  `deployment_branch_policy`, as the plan says, and confirm the policy reads
  null. This is not repo code, so a plain fix is enough.
- f3: Reword the row so it holds for both modes, for example: the action
  requests OIDC tokens to pick the Tailscale identity and to join, plus one
  with audience `vault.io` when vault-role is set.

## Notes

The environment row's "deployment branches left unrestricted" is stronger
than needed, since a branch-name pattern would also work. For kmctl's
arbitrary PR branch names, unrestricted is the practical choice, so I left it.
