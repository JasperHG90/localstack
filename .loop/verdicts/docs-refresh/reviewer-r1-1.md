---
type: verdict
title: 'Verdict: docs-refresh reviewer round 1'
description: 'reviewer verdict for round 1 of docs-refresh: fail.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-11-28T09:55:22+00:00'
slug: docs-refresh
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change is mostly solid. The code leftovers are right: the shebang
recipes, the memex route, alert, panels and firewall rule removal, and the
token-free `.env.example`. The services.json relayout is valid, and the docs
I sampled match the code. One new false claim blocks: the README's Getting
started now puts `localstack login` before the infrastructure apply, which
cannot work on a fresh cluster (f1). The other findings are plain fixes I do
not need to see again: stale docstrings and bundle claims the change made
false, a parser gap in the r1 test, a wrong diagram caption, and nits.

## Checked

- Gates: I ran `loopctl gate stamp` from the worktree myself. Result: `stamp
  green: fbdea80ad0b2a34bd9e10044b6433ecc922598d39be15aec64a08b623506af90`,
  with pre_commit, cli_tests and rows r1 to r7 all passing.
- r1: the test checks `body[0].startswith("#!")` for any recipe whose body runs
  `localstack env`. That matches fails_when for recipes the parser sees. I
  loaded the parser against both justfiles: in applications it lists init,
  destroy, state_rm and the rebuild recipes but not `apply`, which has default
  parameters (f3).
- r2: the regex matches an uncommented `[export] NAME =` line for each of the
  three tokens. It matches fails_when.
- r3: `_memex_deployed` reads uncommented services.tf. The route and alert
  files are checked with comments stripped, the JSON files as raw text, and the
  `.46` 8642 rule as an exact string. It matches fails_when.
- r4 and r5: shell rows, green, and they test what they say. I confirmed the
  two deleted pages and their test are gone, and that roll-out-vault-login-mfa.md
  stays.
- r6 and r7: the test parses the mermaid blocks, checks the type and title
  lines, the macro allow-list and that each Rel uses defined aliases. It
  compares the uncommented `resource "nomad_job"` names in both services.tf
  files with the container aliases. I grepped all of `deployments/`: every
  `nomad_job` is in a services.tf, and all 28 are drawn. memex is excluded.
- r9 (judgment): I read all five blocks against mermaid-c4.md and
  review-checklist.md. Every Container, ContainerDb and ContainerQueue call has
  alias, label, technology and description in that order. Person and System
  calls have three arguments. Every string argument is quoted, so commas,
  semicolons and the apostrophe in "Let's Encrypt" sit inside strings, which
  the C4 lexer reads whole. Each block opens with its type line, then a
  `title`. Every Rel alias is defined in its own block. UpdateLayoutConfig uses
  the documented keys. No syntax faults found, so r9 passes. The image
  versions in the technology fields (HAProxy 3.1, SeaweedFS 4.48, NATS 2.10,
  Prometheus 3.2, Loki 3.4, Tempo 2.10, Grafana 11.5, oauth2-proxy 7.13,
  registry 3.1) and the placements (seaweedfs and ov-dash on orangepi4a, nats
  and ov-carry-over on radxa) match the jobspecs. The caption fault is f4.
- r8 (judgment): I spot-checked against the code:
  - README "What it runs" against every `nomad_job` in both roots.
  - The CLI command list against `cli/src/localstack_cli/commands/`.
  - The hook list against `.pre-commit-config.yaml`. No pytest hook remains.
  - The devcontainer section against the Dockerfile, devcontainer.json mounts
    and bootstrap.sh. loopctl, migrate, ov-sync and ovx are installed, and the
    three bind mounts are right.
  - cli-login.md options and `--format` against login.py, whoami.py and env.py.
  - cli-read-commands.md `monitor` against commands/monitor.py and
    tui/monitor.py: `--refresh` default 5, 0 means manual, `r` and `q`
    bindings, `refreshed_session`, the nomad_manage token.
  - The install how-to: the `cli-v0.2.0` tag exists at e2e1008, the
    pyproject version is 0.2.0, `--version` is defined, MFA enforcement is
    live in identity.tf, and `resolve_repo_root` and `LOCALSTACK_REPO_ROOT`
    behave as cli-deps.md says.
  - edge-routes.md against every acl, use_backend and server in haproxy.hcl.
    They match.
  - cluster-roles.md: the `local_ov_sync` and `smoke` groups and the
    `admin_join`/`admin_leave` recipes exist.
  - openviking.md: decision 0022, `keyword_fields`, `reasoning_effort` and
    `ov_user` exist.
  - placement.md and the radxa page: ov-carry-over is pinned to radxa.
  - manifesto: database.tf really holds a static `random_password` per role.
  - memex.md: embark holds static port 8000 on the Jetson.
  - No CONSUL_TOKEN bridge claim is left in docs/ (the
    delete-a-lost-session page uses a manual bridge on purpose).
  - The memex mentions left in docs/ are marked staged or conditional.

  Only f1 contradicts the code in user-facing docs. f2 covers the leftovers in
  docstrings and `.okf/`.
- Dashboards: I parsed services.json and cluster-overview.json and painted
  every gridPos onto a 24-column grid. There are no overlaps, no empty rows and
  no duplicate panel ids. Hermes, Redis, Vault and Registry each moved up by
  the 11 rows the Memex block held.
- Code: the justfile shebang recipes, the services.tf firewall edit and its
  staging comment, the haproxy.hcl removals, the alert removal and the Bifrost
  alert text (hermes really routes through Bifrost, per hermes.hcl), and the
  env.py docstring.
- Slop: no em dashes and no ` -- ` in added prose. Backticked paths in added
  lines resolve to files, or are Vault paths, URLs or image names. Semicolon
  splices are in f5.

## Findings

- f1 (blocking): Step 2 of README Getting started fails on the fresh cluster
  that step 1 just bootstrapped. `localstack login` needs the userpass mount
  and operator user from deployments/infrastructure/identity.tf. The
  `vault.lab` edge it is pointed at is nomad_job.haproxy in the same root.
  Neither exists before step 3. The first infrastructure apply has to run on
  the bootstrap root token, which docs/reference/bootstrap-secrets.md and
  .okf/components/deployer-credentials.md place in /opt/vault/init.json, and
  this change also took the token lines out of .env.example. The README should
  say how the first apply gets credentials, and that `localstack login` works
  once the infrastructure root has created userpass and the edge, or scope the
  login step to a cluster that is already provisioned. The fix decides what a
  new operator runs first, so I want to see it.
- f2: Plan item P7 was to stop treating an injected root token as the default.
  These still state it: three CLI docstrings (shims.py, `_common.warn_if_environment_shadows`,
  vault_token_file.py), localstack-cli.md item 4, which describes an env.py
  docstring this diff rewrote, and deployer-credentials.md's "What F8 still
  owns", which lists the `.env.example` cleanup this ticket did. Reword them.
- f3: Widen the header regex, for example allow `=` in the parameter list and
  anchor on the trailing `:` that is not `:=`. Add `apply` to the parser test.
- f4: Reword the caption ("Arrows point from the caller to what it calls"
  fits every Rel on that diagram), or flip the four arrows.
- f5: Split the semicolon splices. Name `.github/actions/openviking-sync` in
  the README's hook sentence.

## Notes

`.ssh` in the worktree is the gitignored local symlink, as the briefing said.
I left it out of the review.
