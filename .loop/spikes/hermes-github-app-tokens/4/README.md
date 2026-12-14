---
type: spike
title: Spike hermes-github-app-tokens/4
description: does vault-plugin-secrets-github v2.4.0 register by SHA-256 from a plugin_directory in Vault 2.0.3, mount, take a config and a permission set, and survive a non-dev restart and unseal?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-14T11:37:24+00:00'
slug: hermes-github-app-tokens
n: 4
outcome_written: true
---

# Spike hermes-github-app-tokens/4

does vault-plugin-secrets-github v2.4.0 register by SHA-256 from a plugin_directory in Vault 2.0.3, mount, take a config and a permission set, and survive a non-dev restart and unseal?

The command exited 0:

```
uv run python -I /tmp/claude-1000/s/135819351836/scratchpad/spike-r2/plugin_spike.py
```

## Outcome

Exit 0. Vault 2.0.3 (local, arm64) with file storage and `plugin_directory` registered vault-plugin-secrets-github v2.4.0 by `-sha256` (catalog shows `version v2.4.0`). A wrong sha256 is refused when mounting ("checksums did not match"). `vault secrets enable -path=github -plugin-name=github plugin` mounted it. `github/config app_id=... prv_key=@key.pem` accepted a throwaway key only in PKCS1 form (`openssl genrsa -traditional`); OpenSSL 3's default PKCS8 key got a 400, "key is not a PEM formatted RSA private key". GitHub's App keys are PKCS1. A `permissionset` with contents/pull_requests/issues write, actions/metadata read, `repositories` and `org_name` was stored as written. Minting failed as expected, with a 500 and GitHub's 401 "A JSON web token could not be decoded". After a stop, restart and unseal, the mount, config, permission set and `running_sha256` were all still there and the plugin relaunched.
From the source: installation is chosen by `installation_id`, or by `org_name`, which matches `Account.Login` case-insensitively against `/app/installations`. That match works for a personal account too, at the cost of one API call per mint. Ad-hoc `github/token` stays open on the same mount, so the Vault policy must grant only `github/token/<set>`.
Settles risk 2 for loading, registration and restart. Limits: it ran the linux-arm64 binary on arm64 while firebat is amd64. `linux-amd64` is published with the same SHA256SUMS. The amd64 binary was not executed.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/plugin_spike.py`: a copy of `/tmp/claude-1000/s/135819351836/scratchpad/spike-r2/plugin_spike.py`, which the command used
