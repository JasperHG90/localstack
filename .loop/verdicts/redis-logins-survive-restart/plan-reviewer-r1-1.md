---
type: verdict
title: 'Verdict: redis-logins-survive-restart plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of redis-logins-survive-restart: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.6
  at: '2026-12-27T03:56:23+00:00'
slug: redis-logins-survive-restart
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary
No open risk could break the plan. Spike 1 answers the listed risk, and the one unlisted risk worth testing (a root-owned volume directory) holds in a local run.

## Checked
- Spike 1's scripts and output: with Vault 2.2.3 and redis:7-alpine, a login Vault made survives `docker kill`, keeps its prefix limit and renews. A changed admin password takes effect, a revoked login stays gone, and the file holds hashes only.
- The code: `redis.hcl` has no aclfile and no volume today; the loss described in P1 matches the comments in `redis.hcl` and `database.tf`. `services.tf` already makes dynamic host volumes on radxa, so the volume has a working pattern.
- Unlisted risk: the spike used a Docker named volume, which starts out owned by the redis user. The `mkdir` volume may be root-owned. I ran the spike's `start.sh` in local Docker with `/data` root-owned and mode 0700: the image's entrypoint changed the owner and `ACL SAVE` wrote the file. This was Docker, not Podman on radxa.
- Facts against prose: P1, G1 and O1 match the intent. One outcome, no split needed.
- I did not read or change anything on the live cluster.

## Findings
None.

## Notes
For the build, none of these blocks:
- Row r4 names `embark.hcl`, whose comment (lines 240-244) says logins are only in memory, but O1's touches leave out `deployments/applications/services/embark.hcl`. Editing that comment re-registers embark from the applications root and may restart it.
- The login embark holds now is already gone from Redis. The change cannot bring it back, so embark needs one restart after the new Redis is up and before r3's kill test.
- A login made or revoked in the last few seconds before a crash is not saved. The spike states this.
- A login whose revocation Vault gives up on would now outlive a Redis restart, where before the restart removed it. It stays limited to its own prefix.
