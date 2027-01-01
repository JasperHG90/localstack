---
type: verdict
title: 'Verdict: hermes-market-plugins reviewer round 1'
description: 'reviewer verdict for round 1 of hermes-market-plugins: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-01T19:58:07+00:00'
slug: hermes-market-plugins
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. I found no defect in the setup script, the guard, the tests or the how-to. One comment in the job is inaccurate. It is cheap to fix before the first deploy, and the fix need not come back to me.

## Checked

**Gates.** My first `gate_stamp` was red: `cli_tests` had 20 failures and 18 errors. The saved output shows `OSError: [Errno 28] No space left on device`; `/tmp` is a 7.9 GB tmpfs that other sessions had nearly filled. With space free again, a second stamp was green on the same fingerprint (c934734a...): `pre_commit`, `cli_tests` and r1 to r11. `kmctl check` passes.

**Setup script, read.** The download, checksum and unpack are all in the `if` condition, so `set -e` does not stop the script when one fails, and the old folders are removed only after all three pass.

**First deploy with a failed download, settled from the source of Hermes 1.1.2, not run.** `PluginManager._discover_and_load_inner` loops over the manifests it finds on disk and uses `plugins.enabled` only as a filter (`gate_manifest`). A name with no folder is never looked up, so it causes no error and, in this path, no warning. Hermes starts without the two plugins. The next deploy that downloads them adds them.

**Rows r1 to r8, r10, r11.** I read each test against its `fails_when`. They run the real rendered script with a stand-in curl, and r4 and r5 also assert that curl was asked for the archive. r7 covers all the listed sessions and the `tool_call` shapes, and checks that the other five tools pass. r9 uses the existing skeleton test. The SHA-256 of both `plugin.js` files match the source I have at that commit.

**r12 (judgment): holds.** Step 5 says to replace both page files and to run the command again, which rebuilds if the lock file changed, and that the page builds only the first time. Source: the page posts `/install` only when `!setup.ready`; `environment_python` does not compare the lock file, so an old environment stays ready; `ensure_project_environment` hashes the manifest and lock file.

**r13 (judgment): holds.** The page's form requires the address before Install, and the page opens only with one saved. The command's `--email` is optional, and the worker refuses filings without it. The how-to says to keep it out of the public repository. Running again without `--email` keeps the saved address.

**r14 (judgment): holds.** Step 4 says every session with the tools can search an added file, and names scheduled jobs and other agents.

**Desktop claims.** `desktop-plugins` is in the Hermes home of that computer. Hand-copied plugins are on by default, since neither page sets `defaultEnabled`. The palette entry is `Open Market Desk`. Hermes Desktop itself was not run, by me or by the spikes.

**Guard.** The refusal comes before the session checks. The page's upload route does not use the tool, so the operator can still add files.

**Repo rules.** No personal data in the diff; the only address is `you@example.com`. The how-to has the four sections, and the indexes and component page are updated. No decision record is needed for this feature.

## Findings

- **f1** (nit, not blocking): `hermes.hcl` line 189 says "without the pages that Hermes Desktop reads from its own computer". The loop copies the whole `market-desk` folder, `desktop/plugin.js` included. What is true is that the copy on the server does not reach Hermes Desktop. Only the comment is wrong. Fix it now, because a later comment edit registers the job again.

## Notes

- Moving to another commit also means changing `COMMIT`, `ARCHIVE_SHA256` and `PAGES` in `test_hermes_asks_diagnostician.py`. The component page does not list them, but the tests fail until it is done.
- Still open, as the plan says: the live `hermes plugins list` after a second deploy, and the operator following the how-to once.
