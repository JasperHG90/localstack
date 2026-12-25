---
type: spike
title: Spike mlflow-tracing/1
description: 'does mlflow-oidc-auth accept both Vault issuers: lab-provider browser sign-in with groups from the id_token, and identity-token bearers from /v1/identity/oidc?'
tags:
- spike
generated:
  by: process:loopctl/2.4.0
  at: '2026-11-29T19:50:52+00:00'
slug: mlflow-tracing
n: 1
outcome_written: true
---

# Spike mlflow-tracing/1

does mlflow-oidc-auth accept both Vault issuers: lab-provider browser sign-in with groups from the id_token, and identity-token bearers from /v1/identity/oidc?

The command exited 0:

```
uv run --no-project -q --with mlflow-oidc-auth==11.5.0 python -I /home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r1/check_r1.py
```

## Outcome

mlflow-oidc-auth 11.5.0 passes all 20 checks (exit 0). One `AUTH_PROVIDERS` registry holds two `oidc` providers: `vault` (issuer `.../v1/identity/oidc/provider/lab`, used for browser sign-in) and `vault-workload` (issuer `.../v1/identity/oidc`, `interactive: false`). The plugin fetched live JWKS from both Vault discovery URLs (12 and 9 keys). It picks the provider by exact `iss`, then checks keys and `aud` for that provider alone. A wrong `aud`, a key from the other issuer and an unknown issuer are all refused.
Browser sign-in reads `groups` from the signed id_token, and by default never takes it from UserInfo. Sessions live on the server and never verify the opaque access_token. Plugin access tokens sent over Basic auth give workloads a second route.
This rules out the "single `OIDC_ISSUER`" worry and settles R1: the plugin fits. Config the plan needs: `OIDC_SCOPE="openid email groups"`, because Vault advertises no `profile` or `offline_access`. Also `OIDC_USERNAME_FIELD=email`, `OIDC_DISPLAY_NAME_FIELD=email`, `OIDC_GROUP_NAME` set to Vault group names, and `OIDC_CLIENT_SECRET_VAULT`.
Limits: the bearer tokens were minted locally against the plugin's real validator, so no real Vault token was used and no live login ran. A workload's identity-token role must carry an email or preferred_username claim, and its user must already exist (as an external service account) or pass the group gate.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/check_r1.py`: a copy of `/home/vscode/.claude/jobs/56d7fb2b/tmp/spike-r1/check_r1.py`, which the command used
