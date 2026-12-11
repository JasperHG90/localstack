---
type: verdict
title: 'Verdict: jobspec-bucket-refs reviewer round 1'
description: 'reviewer verdict for round 1 of jobspec-bucket-refs: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:27:28+00:00'
slug: jobspec-bucket-refs
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. All five service files now take their bucket name from `aws_s3_bucket.seaweedfs["<name>"].bucket`, passed in through `services.tf`. The blanket bucket `depends_on` is gone from openobserve and openviking, where the reference now covers it, and the openviking IAM-policy `depends_on` stays. The new test is not vacuous and catches the original literals. The gates are green on my own stamp, and a targeted plan of the five jobs shows no changes. Pass.

## Checked

- Gate stamp, which I ran myself: green. pre_commit passed, cli_tests passed, r1 passed (1 test), r2 passed (9 tests). Fingerprint 5c77494372b5….
- Diff: I read the diff of every changed file. `tf_block_diff.py` against the builder's `before/` copy lists exactly 6 changed blocks: locals, plus nomad_job loki, openobserve, openviking, ov_sync_consumer and registry. Each change is the new `s3_bucket` argument, the narrowed `depends_on`, or a comment outside any heredoc or jobspec. No other attribute moved.
- r1: `_declared_buckets` fails when it parses no names. The test fails when it finds fewer than 5 bucket keys, and it finds exactly 5 (loki, openobserve, ov.conf, ov-sync-consumer, registry), all `${s3_bucket}`. Mutation check: I ran `_hardcoded` on the HEAD versions of the five files. It flags loki, openobserve, ov-sync, openviking-v2 and registry, so putting a literal back fails the test.
- r2: the two parametrized tests cover HCL, YAML and JSON forms. They also check that the checker skips a comment line, a `${...}` reference and a name that is not a bucket. That matches the row's fails_when.
- r3, judged by reading services.tf: each touched job's bucket key matches its job (loki, openobserve, registry, ov-sync, openviking-v2). `local.openviking_ov_conf` feeds `nomad_job.openviking` (`ov_conf = local.openviking_ov_conf`), so the reference does order that job after its bucket. `aws_iam_user_policy.seaweedfs` stays in openviking's `depends_on`. The other three jobs had no bucket `depends_on` to narrow. Only tempo.hcl still holds a literal (`bucket: tempo`), and the plan scopes it out with a named exemption.
- r4, judged on the evidence I have: `plan-targeted.txt` says "No changes. Your infrastructure matches the configuration." for the five jobs and everything they depend on. The full plan errors on the missing Vault secret `default/grafana/telegram`, from another ticket. It lists nomad_job.dash, nomad_job.tempo and terraform_data.openobserve_*, none of which this change touches. Please re-check once you rebase: the full untargeted plan must show no change to nomad_job loki, openobserve, registry, openviking or ov_sync_consumer, and dash and tempo must be accounted for as drift from other work.
- Consistency: the updated assertions in test_openobserve.py and test_ov_fresh_instance.py now check both the template token and the services.tf reference. The only `.okf` mention of the resource (container-registry.md) is still true.

## Findings

None.

## Notes

The added sentence in the services.tf comment above the openviking locals reads awkwardly: "Only values Terraform discovers at plan time are substituted, and the bucket name, which ...". The bucket name is itself known at plan time, so the sentence could be simpler. It is not wrong, so this is not a finding.
