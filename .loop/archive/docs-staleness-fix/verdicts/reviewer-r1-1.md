---
type: verdict
title: 'Verdict: docs-staleness-fix reviewer round 1'
description: 'reviewer verdict for round 1 of docs-staleness-fix: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-13T19:34:09+00:00'
slug: docs-staleness-fix
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. I checked a broad sample of the 69 fixes
against the code and found them correct, and the stamp is green. One fix adds
a new false claim: the manifesto now names OpenViking's key as the only
SeaweedFS exception, but the backup and restore jobs also use static keys.
This is a plain wording fix, so the label is fix, not fail.

## Checked

- gate_stamp docs-staleness-fix (worktree, not cached): green. pre_commit
  exit 0, cli_tests exit 0, eval rows r1 to r15 all exit 0.
- Eval rows: read each command. They are negative greps for the removed
  claims plus positive greps for the added names, a count check of
  .okf/index.md against the folders, the drawio-export hook and kmctl-check.
  Each one fails when its fails_when holds. The worktree's own
  .loop/evals rows.json differs from the primary only by the missing
  `judgment: false` keys, and the stamp used the primary's contract.
- r16 (judgment): I read the full diff against the scan's findings list.
  Every finding is fixed, and the one extra edit (driftwatch README:115) is the
  same false claim as a listed finding. No .okf/decisions file changed. The
  generated indexes match their source descriptions.
- Checked against the code:
  - otel-postgres pinned to ubuntu: otel-postgres.hcl:13-14.
  - firebat CPU: Alloy 180+20, otel-hostmetrics 100 (a system job),
    node-exporter 200, postgres 2000+200 and haproxy 500 commit 3200.
  - Alloy's 192+20 MB: alloy.hcl:389,445.
  - orangepi4a reservations: seaweedfs 2000+100 MHz and 512+96 MB, ov-dash
    200/256, openobserve 2000+20 and 1536+32, openfga 200/128.
  - Five nomad.manage resources: three in machine_roles.tf, two in oidc.tf.
  - Seven buckets in local.buckets, and openviking-v2 is in the durable five.
  - ScrapeJobMissing is in cluster-health.json:611.
  - openviking_embedding_call_duration_seconds is not in the
    prometheus.yml keep regex, and test_openobserve_dashboards.py reads
    write_relabel_configs.
  - Every applications and infrastructure justfile recipe has a bash shebang.
  - The app justfiles set dotenv-filename, read GITHUB_WRITE_PAT, take their
    image tags from deployments/ and build with --platform linux/arm64.
  - The any_ref glob binding is at machine_roles.tf:590-595, and
    localstack-claude is any_ref with bifrost_agent.
  - Bifrost's auth_config admin login is in config.json.
  - openobserve-ci-ingest landed in ce601d9ae on 2026-12-13.
  - The hermes rules admit only .30, and the services.tf comment carries the
    ufw delete command.
  - docs/reference/dash.md, registry-ui.md and nats.md already say what the
    components now say they say.
  - The .okf/index.md counts match the folders (2/62/39/7/6/8).
  - In edge.drawio only the OpenObserve label changed.
- services.tf: the edit is a `#` comment in `locals.firewall_rules`, outside
  any heredoc or templatefile, so the plan does not change.
- Style: the new prose has no em dashes and no new semicolon splices. The only
  lines over 80 columns are front matter, generated index lines and long links.

## Findings

- f1: in .okf/manifesto.md the new sentence "OpenViking's own key for the
  `openviking-v2` bucket is the SeaweedFS exception" is wrong as written.
  deployments/applications/storage.tf also mints static keys for the `backup`
  and `restore` users. The backup-s3 job reads its key from Vault
  (backup-s3.hcl:52-53), and restore-s3 does the same. So at least three
  workloads reach SeaweedFS with stored keys. Name them all, or say "the
  exceptions are OpenViking's openviking-v2 key and the backup and restore
  jobs' keys". Non-blocking: the fix is one sentence.

## Notes

- The new services.tf comment line ("signs people in itself. Alloy is a
  system job...") runs to about 88 columns while the lines around it wrap at
  78. This is cosmetic, and terraform fmt does not care.
- observability-pipeline.md now says "Those 128 MB add to Alloy's 212". It
  then gives the 2026-12-09 headroom (136 MB, so 8 MB left), which was
  measured when Alloy reserved less. The date carries it, but a reader may
  read the 8 MB as today's figure.
- devcontainer.md says "each app's own justfile" loads .devcontainer/.env.
  The migrations and simple_docker justfiles do not, though every image
  justfile does.
- Do not stage the worktree's modified .loop/evals rows.json, as the author
  says.
