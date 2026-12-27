---
type: verdict
title: 'Verdict: redis-logins-survive-restart reviewer round 1'
description: 'reviewer verdict for round 1 of redis-logins-survive-restart: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2026-12-27T04:17:51+00:00'
slug: redis-logins-survive-restart
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. A saved login survives a hard kill with its limits, a deleted one stays gone, and the admin password follows Vault. Three comments or pages still describe the old password file. None needs a second review. Row r3 is not met yet: it waits for the merge and apply.

## Checked

- Gates: `gate_stamp` ran green on tree cc7c7ff6: pre_commit, cli_tests, r1 (2 tests), r2 (2 tests), r5.
- Templating: rendered `redis.hcl` with Terraform's `templatefile`, then parsed the result with `nomad job run -output`, with no cluster contact. The script came through unchanged, and only the Vault path was filled in.
- r1 and r2: the tests run the script and config taken from the jobspec, and kill with `docker rm -f`. In a scratch copy, a start script that drops saved users failed the login test and the password test. One that keeps the old `default` line failed the password test.
- Volume ownership: ran the script on an empty /data owned by root with mode 0700. The image's entrypoint gives it to the redis user and `ACL SAVE` works. This was Docker, not Podman on the node.
- Script: read for `set -e` exits, Redis not yet up, and a failed save. The loop retries in each case.
- r3 (judgment): not checkable in this tree. It is a live check after the apply.
- r4 (judgment): searched `.okf/`, `docs/`, `deployments/`, `bootstrap/` and `README.md`. Nothing still says that any restart deletes the logins. The one remaining manual restart, after a crash within seconds of a mint, is accurate.
- Counts: 16 host volume resources in `services.tf`, matching the page.

## Findings

- f1: `.okf/components/redis.md` line 44 names `secrets/redis.conf`, which no longer exists. The new section lower on the page is right, so the page disagrees with itself.
- f2: `deployments/infrastructure/database.tf` line 42 points at `requirepass` in redis.hcl, which this change removed.
- f3: in `redis.hcl` the comment about the password and `secrets/` now sits above the `local/redis.conf` template, so it reads as false there.

## Notes

- `deployments/applications/services/dash/tiles.json` line 96 also says "(requirepass)". It was loose wording before this change, since callers use ACL users. Fixing it touches another job, so it is left to the author.
- A login revoked within seconds of a crash comes back for good, because Vault has already closed its lease. The comment and the page both say so.
