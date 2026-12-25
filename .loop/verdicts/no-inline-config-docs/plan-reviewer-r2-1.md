---
type: verdict
title: 'Verdict: no-inline-config-docs plan-reviewer round 2'
description: 'plan-reviewer verdict for round 2 of no-inline-config-docs: fail.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:26:35+00:00'
slug: no-inline-config-docs
pass: plan-reviewer
round: 2
body_schema: verdict/1
---

## Summary

The revision fixes both round-1 findings. One new claim conflicts with what the repo records. The plan says nomad_job.prometheus and nomad_job.otel_hostmetrics will not change even though their jobspec text does, and signed row r6 fails the build if they show in the plan (p3). Everything else holds.

## Checked

- p1: oidc.tf's templates at 121 and 599 are the same text, so they share one file. 224 (groups) and 244 (email) each get a file. All of them load verbatim behind a precondition that replaces `{{...}}` with 0. That works for unquoted Vault placeholders such as `{"groups":{{identity.entity.groups.names}}}`. The EMBARK_AUTH__KEYS array moves to `embark/auth-keys.json`. The r1 and r2 detector now covers env lines with a JSON value and escaped-JSON string literals. `prometheus.hcl:226` begins `"{{ with secret \"`, which is not an escaped-JSON opener, so the detector can tell it apart. The shell printf at `registry.hcl:114` is still left as part of the script, which is reasonable.
- p2: O1's touches now list all thirteen new files and the ten test modules, and O3 names the six re-registered jobs. A grep of cli/tests for oidc.tf and the moved jobspecs found nothing new: test_local_ov_sync.py asserts only the `local_ov_sync` role, which is out of scope.
- New design points:
  - Keeping the `{{ with secret }}` wrapper in the jobspec puts s3.json's and registry-ui's actions inside string values, so a round-trip leaves them alone.
  - Kit's `printf` with a backtick raw string is valid Go template syntax.
  - Moving the sts block into `local.seaweedfs_iam` reorders the JSON keys, but r6 compares parsed documents, so key order does not matter.
- The problems, goals and outcomes match the prose. The new oidc scope fits G1's "a job or Vault reads".

## Findings

- p1: resolved. See Checked.
- p2: resolved. See Checked.
- p3: Prometheus and otel-hostmetrics load verbatim, but their jobspec files still change, because the inline body becomes `${var}` and its comments move. The repo's own rule and its component pages say any jobspec text edit, a comment included, shows as a nomad_job change. So the plan will likely list both jobs, and the r6 row as signed would fail. Fix: add the two jobs to the expected changes, with the parse-equal check still required, or spike whether nomad provider 2.5.2 hides a jobspec diff when the parsed job is unchanged. For the OIDC templates, `file()`'s trailing newline must be trimmed for them to stay unchanged. Building will show that, but it is the same claim.

## Notes

The evidence for R1 and R2 is unchanged and still settles both risks.
