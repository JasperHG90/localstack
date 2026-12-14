---
type: spike
title: Spike hermes-github-app-tokens/2
description: can a vault-plugin-secrets-github v2.4.0 permission set pin an App token to contents/pull_requests/actions/issues write plus metadata read with no widening, and do GitHub's docs say such a token cannot create a repo, reach repos outside its installation, or edit .github/workflows?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:36:59+00:00'
slug: hermes-github-app-tokens
n: 2
outcome_written: true
---

# Spike hermes-github-app-tokens/2

can a vault-plugin-secrets-github v2.4.0 permission set pin an App token to contents/pull_requests/actions/issues write plus metadata read with no widening, and do GitHub's docs say such a token cannot create a repo, reach repos outside its installation, or edit .github/workflows?

The command exited 0:

```
uv run python /tmp/claude-1000/s/135819351836/scratchpad/spike-r3/check_r3.py
```

## Outcome

Desk check only: plugin source at tag v2.4.0 and docs.github.com, read with unauthenticated GETs. No App was created and no token was minted. 9 of 9 claims were found.
- (a) `github/token/<set>` mints only from the stored permission set (`opts := ps.TokenRequest`). It rejects every request field except the set name with a 400 (`withFieldValidator`), so a caller cannot widen the set. Limit: plain `github/token` accepts whatever permissions the caller names, so the Vault policy must grant `github/token/<set>` only.
- (b) Installation tokens can call `POST /user/repos`, but it needs Administration or "Repository creation" write, and neither is in the five (https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps, https://docs.github.com/en/rest/authentication/endpoints-available-for-github-app-installation-access-tokens). A token "cannot be granted access to repositories that the installation was not granted access to" (https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app). Rerun and `workflow_dispatch` need Actions write. Editing `.github/workflows` needs the separate Workflows permission (https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app).
- Settles risk 3 on paper only. Still unproven until a real App exists, so the eval must test it end to end: a 403 on `POST /user/repos`, no org private repos visible when the App is installed only on the user account, and a refused push under `.github/workflows`.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_r3.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r3/check_r3.py`, which the command used
