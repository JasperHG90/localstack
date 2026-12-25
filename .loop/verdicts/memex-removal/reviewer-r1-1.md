---
type: verdict
title: 'Verdict: memex-removal reviewer round 1'
description: 'reviewer verdict for round 1 of memex-removal: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-29T19:09:48+00:00'
slug: memex-removal
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. Both roots drop every memex resource,
and the operator's read-only plans match the plan's lists exactly: 11
destroys in applications, and 7 destroys plus the 4 named in-place updates in
infrastructure. Gates and every command row pass in my own stamp. The guard
test reads the files it allows and fails on any tracked mention outside them.
Rewritten comments and docs are true, with one exception. One explanation
page now holds hermes-dashboard up as an example of four rules, and it breaks
one of them on purpose. That is a docs fix I trust without another look, so
the label is fix.

## Checked

- Gates: `loopctl gate stamp` from the worktree printed `pass gate
  pre_commit`, `pass gate cli_tests`, `pass eval-row r1` to `r4`, `stamp
  green: 9ad7b139...`.
- Terraform diff read in full for both roots. `local.vault_oidc_issuer` is
  still read by hermes and ov-dash, so it is not orphaned, and
  `local.nomad_oidc_issuer` is gone along with its only reader.
  `app_user_group_members = {}` and the empty `app_user_groups` feed
  `all_app_user_group_ids`, which leaves the smoke assignment with only
  `vault_identity_group.smoke`. That matches the in-place update. The secrets.tf
  "bifrost_hermes_key below" is correct: it is at line 152, after
  embark_registry_credentials at line 55. The comment edits in embark.hcl,
  dash.hcl, prometheus.hcl and the deploy-policy heredoc match the plan's
  re-registration list.
- r1: I read `cli/tests/test_no_memex.py`. It walks `git ls-files`, skips only
  `.loop/` and KEPT_FILES (the ADRs 0005, 0006, 0011, 0018, 0029 and 0036,
  `decisions/index.md`, `components/memex.md` and itself), and checks
  line-level exceptions for the components index entry, the `memex_oidc.tf`
  rule line, past log lines read from `c7e1a695` (an ancestor of main), and
  lines naming `0036-remove-memex`. `test_the_scan_reads_the_kept_files`
  opens two allowed files and the past log, so it meets the "never opens an
  allowlisted file" clause. The jobspec and folder are checked for absence. No
  tracked binary file outside `.loop/` contains memex (I grepped them).
- r2 and r3 pass in the stamp. r3: `test_memex_staged.py` is deleted. The
  fixture renames (memex to openviking or dash) leave no duplicate job ids
  (19 unique), and the counts in the docstrings still hold.
- r4: `kmctl check` reports all checks passed. Index descriptions for
  components/memex, vault-oidc-provider, nodes/jetson-orin-nano and both
  proposals match their front matter exactly (compared by script).
- r5 (judgment): I can only judge the pre-apply half. The plans you reported
  match the plan's lists. Post-apply state and the KV purge are still open
  until the operator applies.
- Probe 1, counts: oidc.tf now has 3 keys (lab, hermes_dashboard,
  identity_tokens) and 6 clients. 14 `nomad_dynamic_host_volume` blocks, and
  8 application volumes with 7 mounted. ADR 0036's 180-day rule matches
  gcs-backups. Its claim about ADR 0018 (destroy = false, then a later destroy)
  matches 0018. `default/postgres/<role>` is written by secrets.tf:1-4.
- Probe 3, evidence commits: `be88f27e` is the
  backup-swap-memex-for-openviking commit, `b2499895` the R6 merge, `14e56ff`
  the R5 commit. All exist and match.
- Probe 6: removing the memex parametrize case is fine. The fixture has no
  Failed or Lost counters, the docstring's numbers describe the live API, and
  the edited docstring no longer cites memex's 31.

## Findings

- f1 (docs, not blocking): `docs/explanation/vault-oidc-tokens.md:11` says a
  self-verifying service "as hermes-dashboard does, has to follow four
  rules". Rule 3, "Set `access_token_ttl` to match", is the opposite of what
  `vault_identity_oidc_client.hermes_dashboard` does, and oidc.tf says why:
  the plugin discards the access token. Rule 4 is about loopback redirects,
  and hermes-dashboard uses an https callback. Fix: cite hermes-dashboard
  only for rules 1 and 2, say rule 3 binds only a client that caches
  `expires_in` (unlike hermes-dashboard's plugin), and say the rules came out
  of building a since-removed client (ADR 0036).

## Notes

- Probe 2: `postgres-dynamic-credentials.md` puts `<app>` in place of memex
  inside recorded spike output, and `plan-premise-sweep.md` uses "the memory
  server". Both pages say so up front in their callouts, so a reader is told
  the name was swapped. Read that way, the history is not misrepresented. The
  operator asked for every trace removed, and these pages are not on the
  plan's kept list.
- Probe 5: the guard also accepts `.okf/.acks/*` lines naming
  `decisions/0036-remove-memex`, and a second log line that names ADR 0036.
  Both cite the new record by file name, and kmctl writes the ack. This goes
  beyond the eval's wording, but not beyond what the eval means.
- `deployments/infrastructure/services.tf:41-42` now has two blank lines where
  `memex_data` was. Several rewritten `###` comments run past 80 columns. The
  roots already have many such lines, so neither is a finding.
