---
type: verdict
title: 'Verdict: openobserve-dex-signin reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-dex-signin: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T13:16:56+00:00'
slug: openobserve-dex-signin
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

Stage 1 of the Dex sign-in is correct and keeps the safety order: Dex and OpenObserve's Dex SSO are live while oauth2-proxy-openobserve still fronts openobserve.lab. Root login and ingest are unaffected. The tests check what rows r1 to r7 claim, the docs agree with the code, and my own gate stamp is green. The one live check not run is a Dex restart, because the deploy token got 403. Spike 11 and the Postgres keys row cover that, and dex.md says plainly that it was not tried.

## Checked

- My own gate_stamp of the worktree came back green (fingerprint 3a4cc657...): pre_commit, cli_tests and rows r1 to r8 all pass (r1 7 tests, r2 4, r3 5, r4 3, r5 3, r6 23, r7 8, r8 1773 plus kmctl check).
- I read the full staged diff (`git diff --cached HEAD`) and every changed Terraform, jobspec, script and test file.
- Correctness, Dex: config.yaml is a native file loaded through `yamlencode(yamldecode(templatefile(...)))` in nomad_job.dex (ADR 0056). It holds no secret: `$DEX_*` env expansion covers storage and the connector, and `secretEnv` covers the static client. The env template reads only `default/dex/*` paths, which is all a bare `vault {}` can read. The job is pinned to ubuntu by digest alone, uses host networking on static 5556, and the health check reads /healthz/ready on 127.0.0.1:5558 via telemetry. The infrastructure root's callback local equals the applications root's `dex_issuer` plus /callback.
- Correctness, OpenObserve: the O2_DEX_* env uses the shared locals, the client secret comes from `default/openobserve/dex` in its own `secrets/dex.env` (no clash with the other template destinations), and native login stays on. `depends_on` gains nomad_job.dex with `detach = false`, so OpenObserve never restarts onto a Dex that is not up.
- Correctness, Vault: the confidential client carries the operators assignment and its key registration, and it is in `local.oidc_provider_client_ids`. Its KV write goes to `default/dex/vault-client`. Group fulladmin holds the operator entity and no policy.
- Correctness, Postgres and firewall: dex is added to the roles list and the database map. The firewall entry admits only 192.168.2.30 to 5556 on 192.168.2.47 and uses the same ssh_user as the other ubuntu entries. HAProxy gets the ACL and backend. The openobserve.lab backend is unchanged at 4183.
- Push script: the root password reaches curl only through `-K -` on stdin, and request bodies go in as files. The script fails on an empty resource list and on a refused write, and posts the role only when it is missing. The API shapes the fake copies (roles listed as names, resources as objects with `key`, `<key>:_all_default`) match spike openobserve-dex-signin/1's output.
- Eval rows: test_dex.py parses the real files and asserts each fails_when clause for r1 to r6. The r6 selection includes the existing test that pins openobserve.lab to the proxy's listen port, which is not 5080. test_openobserve_admin_role.py runs the real script against a stub OpenObserve and real jq. It asserts the POST and PUT bodies, idempotence, the empty-list and refused-write failures, and no password in argv or output. None of these tests is a constant or skipped, and none mocks away the thing under test.
- r9 (judgment), re-run by me with curl: the discovery document names issuer https://dex.lab.orangecluster.nl/dex. `/dex/auth?client_id=openobserve` gives 302 to /dex/auth/vault, which gives 302 to Vault's /ui/vault/identity/oidc/provider/lab/authorize with redirect_uri dex/callback. JWKS serves one kid. https://openobserve.lab.orangecluster.nl/ and /config/dex_login answer 403 with the oauth2-proxy sign-in page, so the proxy still gates the route. dex.md records the memory figure (8.9 MiB idle; 25 to 35 MB in spike 11). I accept the author's loopback dex_login, fulladmin and ingest checks as reported, since they need the SSH tunnel. The Dex restart kid check was not run live. That gap is honest and documented, and the operator's browser sign-in, which the follow-up ticket waits for, comes after it anyway.
- Consistency: ADR 0057 is a draft written by kmctl. dex.md, openobserve.md, edge-proxy.md, ubuntu.md, cluster-c4, edge-routes.md and vault-human-auth.md match the code. The new claim that Nomad's binding rule reads `groups` is true (nomad_acl_binding_rule.developer, oidc.tf). The rotation trap in dex.md and the ADR matches spike 11: max-age runs to the next rotation, with a 120 s floor. The layout rule holds: the client is in oidc.tf, the group in identity.tf, the role in database.tf, KV in secrets.tf, and the job, firewall and push in services.tf.

## Findings

None.

## Notes

- Two prose lines are longer than 80 characters: docs/reference/edge-routes.md (the paragraph ending "through this route. Vault admits only...") and .okf/components/openobserve.md (the line "in the infrastructure root admits ... so it needs no rule of"). No gate caught them. They are worth rewrapping when someone next edits those files.
- .okf/summary.md also trims words that have nothing to do with Dex, including dropping "and only reads the cluster" from the CLI sentence. This looks like the author keeping the summary near its word limit (529 words now, 531 before).
- The worktree also has an unstaged change to .loop/spikes/nomad-log-job-label/9/files/job.nomad.hcl, made by an accidental `nomad fmt`. Keep it out of the ticket commit.
- The operator may want to run one `nomad alloc restart` on dex and compare /dex/keys before the proxy-removal ticket. The kid now is 8e39b356d1e6bf7998a647bc8498f433d71a96b2.
