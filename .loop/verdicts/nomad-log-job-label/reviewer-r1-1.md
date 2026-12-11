---
type: verdict
title: 'Verdict: nomad-log-job-label reviewer round 1'
description: 'reviewer verdict for round 1 of nomad-log-job-label: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T11:12:15+00:00'
slug: nomad-log-job-label
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan says. The nomad_alloc file targets and relabel rules are unchanged byte for byte. `loki.source.file "nomad_alloc"` now forwards only to `loki.enrich "nomad_job"`, which feeds the same two receivers as before. A poststart sidecar with restart mode delay writes the file-SD file, and the ACL policy's job_acl names the right job, group and task. Resources total 128 MB and 200 MHz. My own gate_stamp is green. The only finding is one unwrapped markdown line.

## Checked

- Ran gate_stamp myself: green, fingerprint c7b0cfc3c41c1e3402a2df8e929690d2f56e2305d482312a8ed4f86b51d1e30d. pre_commit and cli_tests passed. r1 ran 3 tests, r2 ran 5, r3 ran 8, r4 ran 63, r5 ran 1658, all passing.
- Policy against the jobspec: alloy.hcl has `job "alloy"`, `namespace = "default"`, `group "alloy"` and `task "nomad-allocs"`. These match the job_acl in machine_roles.tf, and rules_hcl grants only read-job. The policy sits beside the existing `nomad_acl_policy` deploy and dash_read in machine_roles.tf, so it follows terraform-file-layout. No new .tf file.
- Script: no `${`, `%{`, `<<<<` or `>>>>`. The template variable is at column 0 of a plain `<<EOSCRIPT` heredoc. The script writes a tmp file, then calls os.replace. The node filter and task_states=false are url-encoded. On an exception the loop keeps the last file, logs, and sleeps. NOMAD_TOKEN comes from identity env=true, and the socket from NOMAD_SECRETS_DIR.
- databases-metrics: `git diff main...` leaves `otelcol.processor.transform "openobserve"` and its statements alone. main moved past the base (6630c2b to 13da8c5), but `git diff HEAD main` shows no change under deployments, cli, bootstrap or docs, so the apply carries that work.
- Test strength, r1: the job_acl dict is compared exactly. rules_hcl is compared exactly after whitespace normalisation, so an added capability fails. The provider is pinned.
- Test strength, r2: the tests use a real UnixStreamServer. The query is checked with parse_qs equality and the token header is checked. The targets list is compared exactly. An inode change proves the rename, and the test checks that no temp file is left. A 403 raises and leaves the file unchanged. One gap: the swallowed-exception path of the long-running loop is not exercised. It is two lines and is not worth a finding.
- Test strength, r3: hook, sidecar, restart mode, image digest, NODE_ID `$${node.unique.id}`, delimiters and destination are each pinned. The heredoc shape is checked by regex. The rendered data is compared to the script plus one newline. The `_memory`/`_cpu` values are exact and memory_max is refused.
- Test strength, r4: the file_match block is compared as a verbatim string. The relabel (regex, target_label) list is compared exactly. forward_to sets and labels_to_copy are exact. The test pins `--stability.level=experimental`.
- r6, the live row, is pending until the apply. It is not judged failed.
- Docs: monitoring.md adds the nomad_job column and the latency of about 25 s (10 s poll plus 15 s refresh), which is consistent. The observability-pipeline paragraph, the cluster-c4 sentence and ADR 0052 (draft) match the code. The ADR states the namespace-wide reach of read-job as an accepted cost.
- Comments in alloy.hcl, machine_roles.tf and the templates record reasons and measurements, as minimal-comments allows. The Ansible comment does not name Alloy, as the plan requires.
- No client data: test data uses invented job names and UUIDs. A grep of the staged diff for ticket-id patterns finds nothing.

## Findings

- f1 (nit, not blocking): `.okf/components/observability-pipeline.md` line 193 is 120 characters. It starts "makes this the rule for any job that reads Nomad state." Reflow the paragraph to 80 columns.

## Notes

The poller lists allocations only in the `default` namespace, because the request carries no namespace parameter. Every jobspec in the repo uses `default`, so this is fine today. A job added in another namespace would ship without nomad_job.
