---
type: eval
title: 'Eval: hermes-github-app-tokens'
description: 'Definition of done for hermes-github-app-tokens: 10 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T15:11:22+00:00'
slug: hermes-github-app-tokens
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus-5.5
  hash: 53b16762f97148c18eabac6143eeefc5d03e61358041e74c0e4eb6561ebdaac1
  at: '2026-12-14T15:11:22+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: the refresher writes a GitHub token to the shared file atomically and mints a new one once fewer than GH_MARGIN_SECONDS are left, so the file never holds a token with less than the margin left while Vault answers
  Fails when: after a poll the file holds a token whose expires_at is under the margin while the faked Vault would mint a fresh one, or a reader can see a partly written file
- r2: when Vault fails or times out, the refresher keeps the last good token in the file, keeps running and retries; the file never holds the Vault token
  Fails when: a Vault error empties or deletes the file, ends the refresher, or the Vault token's text appears in the file or the refresher's output
- r3: github_app_create.py exchanges the manifest code and writes the App id and PKCS1 private key only to Vault's github/config, then prints the install URL
  Fails when: with GitHub and Vault faked, the private key reaches a file on disk, stdout or stderr, or the Vault write misses the App id or key
- r4: the hermes job runs github-token-refresher as a prestart sidecar task with its own Vault role, and hermes's git (credential helper) and GitHub MCP server (sh wrapper) read the token from the shared file; no task reads default/hermes/github and GH_TOKEN is gone
  Fails when: the rendered jobspec lacks the sidecar task or its vault role, a template still reads the KV path or sets GITHUB_PERSONAL_ACCESS_TOKEN or GH_TOKEN from Vault, or the git or MCP config does not read the file
- r5: Terraform defines the github mount, the hermes permission set with exactly contents, pull_requests, actions and issues write plus metadata read, and a jwt-nomad role bound to job hermes and task github-token-refresher whose policy reads only github/token/hermes
  Fails when: the permission set holds a permission outside those five (administration, workflows included), the policy grants the bare github/token or any other github path, or the role is not bound on nomad_task
- r6: the Vault server config sets plugin_directory, the Ansible role installs the pinned plugin binary there only if its SHA-256 matches the pin, and Terraform registers it by that same SHA-256 and version
  Fails when: the rendered vault.hcl has no plugin_directory, the install task does not compare the pinned SHA-256, or the Terraform registration's checksum or version differs from the Ansible pin
- r7 (judgment): on the cluster: vault plugin info shows the pinned version and SHA-256, github/ is mounted, github/config holds the App, and a read of github/token/hermes with the refresher role returns the five permissions and an expiry at most 1 hour out, while github/token and reads under hermes's own role are denied
  Fails when: any of those reads differs, or a denied read succeeds
- r8 (judgment): inside the hermes alloc: a PR opens and a workflow re-runs on a personal repo, repository creation and a push under .github/workflows are refused, the organization's private repos are not listed, git and an MCP call work across a token renewal with no task restart, and no GitHub token is in the data volume's .env
  Fails when: any of those checks differs from the behavior
- r9 (judgment): the operator has revoked the classic PAT and default/hermes/github is deleted
  Fails when: the PAT still authenticates or the KV path still exists
- r10: a draft decision record says how cluster agents get GitHub credentials, the hermes and Terraform-roots pages match, and the knowledge bundle stays valid
  Fails when: kmctl check fails, or no draft record covers the GitHub App choice
