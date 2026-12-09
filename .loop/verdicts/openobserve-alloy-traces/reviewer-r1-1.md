---
type: verdict
title: 'Verdict: openobserve-alloy-traces reviewer round 1'
description: 'reviewer verdict for round 1 of openobserve-alloy-traces: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-09T05:16:36+00:00'
slug: openobserve-alloy-traces
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. Alloy's batch processor now feeds both the unchanged Tempo exporter and an otlphttp exporter to OpenObserve. The infrastructure root owns the KV path and writes a placeholder. The applications root mints the token over an SSH tunnel and pipes it into `vault kv patch`, so no secret reaches argv, output or state. The firewall admits all five nodes. Each eval row's test checks its fails_when. My stamp is green. I have three non-blocking findings: two hardening points on the mint script and one line-wrap nit.

## Checked

- Gates: I ran `gate_stamp openobserve-alloy-traces` myself. It came back green, fingerprint 43f2011ab795…, with pre_commit and cli_tests passing and r1 (9 tests), r2 (14), r3 (11), r4 (2) and r5 (914 plus kmctl check) all passing. The kmctl-check line in the stamp's stderr comes from loopctl's state commit in the primary checkout (`.okf/proposals/index.md`), not from this tree.
- Read the full staged diff against main, and every changed Terraform file, jobspec, script and test.
- Vault provider 5.3.0 (from the lock file): `disable_read` passes `terraform validate` on `vault_kv_secret_v2`, and in that provider it skips the data read on refresh. With `ignore_changes = [data_json]`, the infrastructure state keeps only `unset`. `.path` resolves to `secret/data/default/alloy/openobserve`, the same shape other infrastructure jobspecs use. The `nomad-workloads` policy grants read on `secret/data/<ns>/<job>/*`, and alloy runs in namespace `default`, so a bare `vault {}` is enough.
- Alloy: the template renders to `secrets/` with no trailing newline and `change_mode = "restart"`. `/secrets/openobserve_token` matches the podman `/secrets` mount other jobs use. `local.file` with `is_secret = true` feeds `otelcol.auth.basic` (user `alloy`). The Tempo block is byte-identical; the test pins it verbatim. The templatefile change cannot alter other `${}` in the file, because it already went through templatefile with `{}`.
- Mint script: `set -euo pipefail`, and `token=$(find_token)` exits on a curl or jq failure. The root login reaches curl as `-K -` config on stdin through the printf builtin. The password charset is limited to `-_` (from `random_password.openobserve_root`), so the curl config quoting is safe. The token goes to `vault kv patch ... token=-` on stdin. It refuses any value that does not start with `o2oi_`. The health wait is bounded at 60 tries 2 s apart. The tunnel goes over a unix socket and the EXIT trap closes it. The list shape `.data[].name/.token` matches spike 3's stdout. Repeat applies run `vault kv patch` with the same value, which writes a new KV version, but the rendered file does not change, so Alloy does not restart.
- `nomad_job.openobserve` `detach = false`: this is an in-place change to a stored provider attribute. Expect one `~ detach` update. It re-registers an identical jobspec, which should not replace the allocation.
- Eval rows, test against fails_when. r1: the placeholder must be non-empty and not `o2oi_`; ignore_changes, disable_read, the path passed into templatefile, `secrets/` with no secret in config.alloy, is_secret and restart are all asserted. r2: exact Tempo block, exact set of batch outputs, endpoint, auth handler, no `password = "` literal and no `o2oi_` in any .tf or .hcl. r3: the stubs run the real script and log argv, and the tests assert no secret in argv, stdout or stderr, no POST when the token exists, a bounded wait, a refusal of a non-token value, the timestamp trigger, no output blocks and a single owner of the KV path. r4: the exact set of five rules.
- r6 (judgment, nothing applied yet): the change should meet it. The apply must check:
  1. The infrastructure plan shows only the new KV resource and an in-place update to Alloy.
  2. After the infrastructure apply, Alloy is running on all five nodes and Loki still receives each node's logs while Alloy holds the placeholder.
  3. The applications plan shows `~ detach` on openobserve, firewall replacement on `openobserve`, and creation of the terraform_data. No openobserve allocation is replaced.
  4. `sudo ufw status` on orangepi4a lists 5080 from .30, .29, .46, .47 and .50.
  5. Alloy restarts within about 5 minutes with an `o2oi_` value in KV.
  6. With the KV token, an OTLP POST gets 200 and `_search` gets 401.
  7. A span posted to 127.0.0.1:4320 on one node is found by trace id in both stores.
  8. A second applications apply logs no "creating" line, and the token list still holds one `alloy`.
- Vault cost: `.okf/components/openobserve.md`, `observability-pipeline.md` and ADR 0044 each say that Alloy, and so log shipping, now waits for an unsealed Vault at allocation start, and they point to `just unseal_vault`. Plan intent item 4 chose a bare `vault {}` on alloy, and the plan review accepted it. The cost is stated plainly, so it does not block.
- Docs and the knowledge bundle: the C4 text, deployment-layers, components, the orangepi4a node page, the summary, the how-to (skeleton test passes) and the rotation steps are accurate. I traced how the rotation command's quoting survives the remote shell. ADR 0044 is a draft, its body is near 500 words, and kmctl check passes.
- No client data: the only email is the operator's own lab domain, which was already in the repo.

## Findings

- f1 (hardening, non-blocking): with host key checking off, a LAN host that impersonates orangepi4a would receive the root admin login. Pinning the host key or using the operator's known_hosts would close this. It matches existing practice, so it does not block.
- f2 (hardening, non-blocking): add `select(.enabled)` or fail loudly when the named token is disabled. Otherwise an apply re-patches a dead token and gives no sign of it.
- f3 (nit, non-blocking): rewrap the long line in `docs/reference/monitoring.md` at 80 characters.

## Notes

Every applications plan will now show the terraform_data being replaced, because of the `timestamp()` trigger. ADR 0044 records this cost.
