---
type: verdict
title: 'Verdict: jobspec-bucket-refs plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of jobspec-bucket-refs: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:12:18+00:00'
slug: jobspec-bucket-refs
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. R1 (the reference renders unknown, or renders a different string, at plan time) is settled by spike 2. State holds `bucket` equal to the for_each key for all five buckets, and the attribute is configured from `each.key`, so Terraform knows it at plan time. The facts in Problems, Goals and Outcomes match the prose.

## Checked

- Spikes: spike 1 failed with a Consul 403 and settles nothing, as the plan says. Spike 2 exited 0 and printed `bucket = "<key>"` for openobserve, registry, ov-sync, loki and openviking-v2.
- On main, the literal bucket sites under `deployments/applications/services/` are exactly the five the plan names, plus `tempo.hcl` (out of scope, with an exemption in the new test). `datalake` and `models` are set nowhere in a jobspec.
- `services.tf`: `nomad_job.openobserve` has `depends_on = [aws_s3_bucket.seaweedfs, nomad_job.openfga]`. openfga must stay and the bucket entry can go. The openviking job also depends on `aws_iam_user_policy.seaweedfs`, which the plan keeps. Terraform records dependencies per resource, not per instance, so swapping the blanket `depends_on` for an instance reference does not weaken the ordering.
- `ov.conf.json` already goes through `templatefile` with `${...}` placeholders, and `scripts/check_openviking_config.py` already json-loads it with placeholders in it. One more placeholder for `bucket` breaks neither.
- Tests that assert the literals: `test_openobserve.py:128` and `test_ov_fresh_instance.py:69` are both in O1's touches. `test_backup_coverage.py`, `test_restore_s3.py` and `test_seaweedfs_buckets.py` read `storage.tf` or the infrastructure root, not the touched files.
- Outcomes: O1 is a behaviour that ships alone. O2 is a support outcome that waits on O1, and `needs: O1` says so. The touches match the prose.

## Findings

None.

## Notes

- A draft ticket, loki-removal, deletes `loki.hcl` and edits `services.tf`. The plan treats tempo as out of scope for that reason but keeps loki in scope. Either landing order works: if loki-removal lands first, the `loki.hcl` edit drops out. The builder should rebase and check which of these files still exist.
- O2's test has to match only the keys that set a bucket (`ZO_S3_BUCKET_NAME`, `S3_BUCKET`, `bucket:`, `bucketnames:`, `"bucket"`). Names like `registry`, `loki` and `openobserve` are also job names, role ARNs and session names in the same files. That is a build detail, not a plan risk.
