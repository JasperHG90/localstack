---
type: plan
title: 'Plan: jobspec-bucket-refs'
description: Feed each applications-root jobspec its SeaweedFS bucket name from the aws_s3_bucket.seaweedfs resource instead of a hardcoded string, with no change to the rendered jobs.
tags:
- plan
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:09:16+00:00'
slug: jobspec-bucket-refs
epic: null
depends_on: []
priority: null
schema_version: '2.0'
---

# jobspec-bucket-refs

Relayed from: none

## Intent

The operator asked on 2026-12-11 why `ZO_S3_BUCKET_NAME = "openobserve"` in
`deployments/applications/services/openobserve.hcl` does not use the bucket
resource. Every SeaweedFS bucket is `aws_s3_bucket.seaweedfs[<name>]`
(for_each over `local.buckets` in `deployments/applications/storage.tf`), yet
the jobspecs and config files in the same root type the name by hand, and the
jobs order on the whole bucket map with `depends_on`.

This ticket passes `aws_s3_bucket.seaweedfs["<name>"].bucket` into each
`templatefile` call in `deployments/applications/services.tf` (and into the
`ov.conf.json` substitution) and uses the variable at these sites:
`openobserve.hcl` (`ZO_S3_BUCKET_NAME`), `registry.hcl` (`bucket:`),
`ov-sync-consumer.hcl` (`S3_BUCKET`), `loki.hcl` (`bucketnames:`) and
`deployments/applications/services/openviking/ov.conf.json` (`"bucket"`). The
reference gives Terraform the dependency, so a blanket
`depends_on = [aws_s3_bucket.seaweedfs]` goes where a reference now covers it;
a `depends_on` on IAM policies stays.

Out of scope: `tempo.hcl`, which ticket tempo-removal deletes. If that file is
still on main when this ticket lands, the new test names it as the one
exemption, which passes once the file is gone. Bucket names in the
infrastructure root (`local.seaweedfs_keyless_jobs`, `backup-s3`,
`restore-s3`) stay literal: that root cannot reference a resource in the
applications root, and `cli/tests/test_backup_coverage.py` already checks
its backup names against `local.buckets`.

Success: `terraform plan` of the applications root, saved to a file, shows no
change to any `nomad_job`, and a new test in `new:cli/tests/test_jobspec_bucket_refs.py`
fails when a file under `deployments/applications/services/` sets a bucket to a
literal name from `local.buckets`.

## Problems

- P1: Jobspecs and config files in the applications root hardcode SeaweedFS bucket names that `aws_s3_bucket.seaweedfs` already owns, and order on the whole bucket map with a blanket `depends_on` instead of a reference.

## Goals

- G1: Each job reads its bucket name from the bucket resource, so a rename reaches the job and the dependency follows the reference.

## Outcomes

### O1: Jobspecs take their bucket name from aws_s3_bucket.seaweedfs, with byte-identical rendered jobs
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `deployments/applications/services.tf`, `deployments/applications/services/openobserve.hcl`, `deployments/applications/services/registry.hcl`, `deployments/applications/services/ov-sync-consumer.hcl`, `deployments/applications/services/loki.hcl`, `deployments/applications/services/openviking/ov.conf.json`, `cli/tests/test_openobserve.py`, `cli/tests/test_ov_fresh_instance.py`
- checked by: terraform fmt -check, scripts/tf_validate.sh, scripts/tf_block_diff.py, and a saved terraform plan showing no nomad_job change
- seen by: operator

### O2: A test refuses a hardcoded bucket name in an applications jobspec
- kind: support
- goal: G1
- fixes: P1
- needs: O1
- touches: `new:cli/tests/test_jobspec_bucket_refs.py`
- checked by: the test passes on the change and fails when a literal bucket name is put back
- seen by: calling code

## Could invalidate this plan

- R1: A reference to `aws_s3_bucket.seaweedfs[...].bucket` might render as unknown at plan time or differ from the literal, which would rewrite every touched job. Settled: state holds `bucket` equal to the key for all five buckets, and it is a configured argument, so it is known at plan time (spike:jobspec-bucket-refs/2; spike:jobspec-bucket-refs/1 failed on a missing Consul token and settles nothing).
