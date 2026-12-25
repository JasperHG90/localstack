---
type: eval
title: 'Eval: jobspec-bucket-refs'
description: 'Definition of done for jobspec-bucket-refs: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-11T11:12:37+00:00'
slug: jobspec-bucket-refs
signoff:
  signer: delegated:jasperginn@gmail.com/jobspec-bucket-refs-builder
  hash: 07e56b709503918b636f01f58e6ef5722b3b29b5b926e917d006bc71fe3c3b74
  at: '2026-12-11T11:12:37+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: No file under deployments/applications/services/ sets a bucket key (bucket, bucketnames, S3_BUCKET, ZO_S3_BUCKET_NAME and the like) to a literal name from local.buckets in deployments/applications/storage.tf.
  Fails when: any such file sets a bucket key to a literal bucket name, or the test parses no bucket names from local.buckets or finds no bucket keys under services/ (a vacuous check)
- r2: The bucket check flags a literal bucket name it is fed, in HCL assignment, YAML and JSON forms, and skips comment lines.
  Fails when: the checker misses a literal bucket name in any of the three forms, or flags a commented line or a ${...} reference
- r3 (judgment): Each templatefile call (and the ov.conf.json substitution) in deployments/applications/services.tf passes aws_s3_bucket.seaweedfs["<name>"].bucket for the job's bucket, and a blanket depends_on on aws_s3_bucket.seaweedfs remains only where no reference covers it; depends_on entries on IAM policies stay.
  Fails when: a touched job takes its bucket name from anything but the bucket resource, or a depends_on on an IAM policy was dropped
- r4 (judgment): A saved terraform plan of deployments/applications, after rebasing on main, shows no change to any nomad_job resource; every resource it does list is accounted for as one that re-runs on every apply.
  Fails when: the plan lists an update or replace of any nomad_job, or lists a resource the builder does not account for
