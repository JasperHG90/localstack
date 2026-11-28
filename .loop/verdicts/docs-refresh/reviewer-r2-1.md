---
type: verdict
title: 'Verdict: docs-refresh reviewer round 2'
description: 'reviewer verdict for round 2 of docs-refresh: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-28T10:02:34+00:00'
slug: docs-refresh
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

Every finding sent back is fixed in the current tree. The README now gives a
working first-apply path on a fresh cluster, the root-token docstrings and
bundle lines are conditional, the data diagram arrows follow the data, and the
named semicolon splices and the mypy scope are corrected. The stamp is green.
Pass.

## Checked

- Gates: I ran `loopctl gate stamp` in the worktree. Result: `stamp green:
  5fe696e6eae318a8b64b55c032d8ae9d3d30f29dc9c32d9b50a909614288f653`, with
  pre_commit, cli_tests and rows r1 to r7 passing.
- f1: README step 2 now runs `terraform init -backend-config=./vars/backend-config.hcl`
  and `terraform apply -var-file=./vars/prod.tfvars` directly. These match
  the infrastructure justfile recipes without the `localstack env` eval. I
  checked the token sources against bootstrap: `/opt/consul/bootstrap_token`
  (consul_server role, enable_consul_secrets.yml), `/opt/vault/init.json`
  (bootstrap-secrets.md, deployer-credentials.md), and the Nomad management
  token from `nomad acl bootstrap -json` (nomad_server role). `localstack env`
  exports only the three tokens (plus CONSUL_TOKEN), so the four exports in
  step 2 cover what the recipes would supply. The `nomad.manage` data source
  depends on `vault_nomad_secret_role.manage`, so on a first apply it reads
  at apply time, after the role exists. Step 3 installs the CLI and logs in
  with `--vault-addr`, which login.py defines. The note for an already
  provisioned cluster is right.
- f2: shims.py, `_common.warn_if_environment_shadows` and vault_token_file.py
  now describe the root token as a case (a `.devcontainer/.env` that exports
  one), not the default. localstack-cli.md item 4 agrees with the rewritten
  env.py docstring. deployer-credentials.md records the `.env.example`
  cleanup as done. No "injected root" default claim is left in `cli/src`,
  `.okf`, `docs/` or the README.
- f3 (cleared, checked in passing): the regex now matches
  `apply refresh="true" target="":`.
- f4: I read all 17 Rels on the data diagram against the caption "Arrows
  point in the direction data moves". The four from round 1 are flipped
  (seaweedfs to ov_sync_consumer, seaweedfs to backup_s3, gcs to restore_s3,
  openviking to ov_dash) and the rest already followed the data.
- f5: the cluster-c4.md captions and the radxa "until it is back" line are
  split. The mypy hook entry in `.pre-commit-config.yaml` passes
  `.github/actions/openviking-sync`, which the README now names.
- r8 (judgment): the README change is the only user-facing doc these fixes
  touched, and it now matches the code (above). r8 holds.
- r9 (judgment): the flipped Rels keep the `Rel(from, to, "label", "tech")`
  shape with quoted strings and aliases defined in the same block. r6 and r7
  are green. r9 holds.

## Findings

- f1: resolved in README.md Getting started steps 2 and 3.
- f2: resolved in shims.py, commands/_common.py, auth/vault_token_file.py,
  .okf/components/localstack-cli.md item 4 and
  .okf/components/deployer-credentials.md.
- f3: resolved in cli/tests/test_justfile_env.py RECIPE_HEADER.
- f4: resolved in .okf/architecture/cluster-c4.md, data diagram.
- f5: resolved in cluster-c4.md captions, radxa-dragon-q6a.md and README.md.

## Notes

These remarks ask for nothing. Two semicolon splices round 1 did not name
are still in added text: the new ov-carry-over row in radxa-dragon-q6a.md
("It has run once; see ...") and the nomad-oidc-discovery.md description
("today; the history is ..."), which index.md copies. On the data diagram,
`operator -> ov_dash` ("Browses OpenViking through") follows the request
rather than the data. That is defensible, because browsing sends queries. The
infrastructure justfile calls `uv run localstack env` while the README says
`localstack env`. That predates this ticket and does not change the steps.
