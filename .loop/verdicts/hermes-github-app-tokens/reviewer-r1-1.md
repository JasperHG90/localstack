---
type: verdict
title: 'Verdict: hermes-github-app-tokens reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-github-app-tokens: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-14T15:31:38+00:00'
slug: hermes-github-app-tokens
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The Vault side is sound: the plugin pin, the mount, the permission set, the narrow policy and the task-bound role. So are the refresher and the App-creation script, apart from one small ordering bug. The change still fails on the GitHub MCP server. Its `sh -c` wrapper uses `$$(cat ...)`, which reaches the shell unchanged and expands to the shell's PID, so the MCP server never gets the token. The r4 test hides this by rewriting `$$(` to `$(` before it asserts.

## Checked

- Ran gate_stamp myself. It was green, fingerprint 814227e0…: pre_commit, cli_tests and rows r1 to r6 and r10 all passed.
- Read the full diff and every changed file. That covers the vault.hcl.j2 plugin_directory, the get_url task with its checksum (it runs before the config template), the group_vars pin, machine_roles.tf and variables.tf, services.tf, hermes.hcl, config.yaml, gitconfig, the refresher, the script, the manifest, the ADR and the two component pages.
- The `$$` escape, f1. With the real terraform binary in a scratch root I rendered `config.yaml` through `templatefile` and then `yamlencode(yamldecode(...))`, the same way services.tf does. The output still holds `$$(cat /alloc/data/github-token)`. I also put a Terraform heredoc through the same HCL parser Nomad's jobspec2 uses, and `$$(` stayed literal there too. Only `$${` is an escape. Then `sh -c 'export T="$$(cat /etc/hostname)"; echo "$T"'` printed `1096184(cat /etc/hostname)`. Hermes's `_expand_env_vars` (spike 5's source copy, hermes_cli/config.py:1449) only rewrites `${...}`, so nothing downstream fixes it.
- The gitconfig helper. It enters as an interpolated value, which templatefile does not re-parse, and HCL heredocs do not process backslash escapes. The text holds no `${` or `{{`, so it reaches the container intact. `$(cat ...)` strips the trailing newline.
- Plugin registration. Spike 4 registered the plugin with no version flag, Vault read `v2.4.0` from the binary, and a mount with no version worked. So Terraform's `version = "v2.4.0"` matches what the plugin reports.
- The Vault role has the same shape as the other jwt-nomad roles. It binds on nomad_task, has no nomad-workloads policy, and its policy holds only `github/token/hermes`.
- The `.env` file is overwritten with `cp` on every deploy, so no stale PAT survives in /opt/data/.env. No page under `docs/` or `.okf/` still names `default/hermes/github` as live.
- Row r1: the test fails if the refresher never rotates (the left-time assert), if it writes a partial file (the fullmatch regex) or if it leaves temp files behind. That is adequate.
- Row r2: the outage covers the point where the token falls under the margin. The test asserts the file stays the same, the thread stays alive, the refresher recovers and the Vault token never appears. That is adequate.
- Row r3: the test asserts what the Vault write carries, that the key appears in no output and that no file holds it. That is adequate.
- Row r4: weakened by its rendering shortcut (f2).
- Row r5: the test asserts the exact permission dictionary, the single policy path, the nomad_task binding and that no other `github/` grant exists in either root. That is adequate.
- Row r6: the test ties the Ansible checksum and version to the Terraform ones. That is adequate.
- Judgment rows r7 to r9. The code makes r7 and r9 reachable. The manifest is private with the five permissions, and the script writes `github/config` and prints the install URL and installation id. r8 is not reachable for the MCP part until f1 is fixed. git through the helper should work.
- ADR 0064 and the component pages agree with the code.

## Findings

- f1: the `$$(` in the config.yaml wrapper reaches sh literally. Use `$(cat /alloc/data/github-token)`. templatefile and HCL leave `$(` alone. This breaks every GitHub MCP call, which is half of O6.
- f2: the r4 test copies the same wrong belief about the escape, so it passes on the bug. It should render config.yaml the way Terraform does (turn only `$${` into `${`), or assert that the raw text holds `"$(cat {token_file})"` and no `$$(`.
- f3: set `expiry` only after `write_atomic` succeeds, for example `tok, exp = mint(...); write_atomic(...); expiry = exp`. A plain fix, so not blocking.
- f4: add one sentence saying the applications root must not be applied until the second infrastructure apply has created `hermes-github`, or the hermes alloc fails. Not blocking.

## Notes

If a Vault write fails in `/created`, the one-time manifest code is already spent and the App exists without a stored key. The operator then has to make a new key in GitHub's UI. Checking that `github/` is mounted and the token is valid before serving the page would avoid that. This is optional.
