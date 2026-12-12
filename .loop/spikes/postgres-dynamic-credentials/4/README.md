---
type: spike
title: Spike postgres-dynamic-credentials/4
description: on Bifrost 2.7.0, can a Vault-minted Postgres user with ALTER ROLE ... SET ROLE "<owner>" start against tables the owner already owns, land migrations on the owner, keep store state, fall back to itself after RESET ROLE / DISCARD ALL, and be dropped by lease revoke while Bifrost holds sessions?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T19:34:02+00:00'
slug: postgres-dynamic-credentials
n: 4
outcome_written: true
---

# Spike postgres-dynamic-credentials/4

on Bifrost 2.7.0, can a Vault-minted Postgres user with ALTER ROLE ... SET ROLE "<owner>" start against tables the owner already owns, land migrations on the owner, keep store state, fall back to itself after RESET ROLE / DISCARD ALL, and be dropped by lease revoke while Bifrost holds sessions?

The command exited 0:

```
/tmp/claude-1000/s/982613833943/scratchpad/pdc/spike/failmode4.sh /tmp/claude-1000/s/982613833943/scratchpad/pdc/backups/bifrost-20261212T192452Z.dump /home/vscode/workspace
```

## Outcome

Exit 0, fail=0. Every check printed RESULT: Bifrost 2.7.0 ran on Vault-minted users that have `ALTER ROLE ... SET ROLE` to a NOLOGIN owner.
- Session identity: a minted user starts with current_user = owner. RESET ROLE, DISCARD ALL and RESET ALL all leave it on the owner, because they return to the role-level default. Only SET ROLE NONE drops it back to the minted user. The pool's resets do not undo the switch.
- Failure mode 4: the minted user altered a table the owner already owned. It created a table, which got the owner as owner, then dropped it.
- Run 1, empty db: Bifrost was healthy after 63x2s. It wrote 334 migrations: 577 objects owned by the owner, 0 by `v-*`, 0 permission errors in the log.
- Run 2, the restored copy as a second minted user: healthy after 11x2s. Hashes and counts were the same before and after: vk 9, providers 5, keys 6, vk_provider_configs 18, routing_rules 9, migrations 335. The API listed 9 virtual keys and 5 providers. 0 objects owned by `v-*`, 5 open sessions, 0 permission errors.
- Revoke with those 5 sessions open: the role was dropped (0 pg_roles rows) and a fresh login with the old password was refused. Bifrost's /health still returned 200, so the open connections outlive the revoke. Short leases therefore need a restart or re-render before they expire.
This settles risk 1. Limits: Bifrost ran in local docker (bifrost:v2.7.0), not as the Nomad job. The owner was a scratch role, `pdcspike_owner`, not `bifrost`. The store was a copy restored from a dump of the live DB. Cleanup left 0 roles, 0 dbs and no mount.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/failmode4.sh`: a copy of `/tmp/claude-1000/s/982613833943/scratchpad/pdc/spike/failmode4.sh`, which the command used
