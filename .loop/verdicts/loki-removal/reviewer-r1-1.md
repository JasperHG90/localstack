---
type: verdict
title: 'Verdict: loki-removal reviewer round 1'
description: 'reviewer verdict for round 1 of loki-removal: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-11T18:43:42+00:00'
slug: loki-removal
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The removal is complete and correct, and the live state matches the builder's claims wherever I could check it read-only. Every gate and eval row is green in my own stamp. There are two non-blocking findings: a wrong stream name in the draft decision record, and a mentions test that is looser than it needs to be. Neither needs another look from me.

## Checked

- Ran gate_stamp loki-removal. Fingerprint 788213704242..., green. pre_commit exit 0. cli_tests exit 0. r1 passed (8 tests), r2 passed (63), r3 passed (1), and r4 passed (1787, including just pre_commit, the full suite and kmctl check).
- Read the ticket's diff with `git diff --cached HEAD`. HEAD 2ebf9f9f3 is an ancestor of main 3ea018a4e. Diffing against main also shows bifrost-local-provider changes that landed on main after this branch's base. They are not part of this ticket, and the planned rebase before landing will pick them up.
- Deployments. nomad_job.loki, loki.hcl, the loki firewall entry, the loki_data volume, the keyless role, the bucket and writer, and the loki credential are all gone. The dashboard regex and the alert text are updated. In alloy.hcl, the loki.write block and both of its forwards are removed, while the nomad-allocs sidecar, discovery.file and loki.enrich stay. The comment edits in backup-s3.hcl, embark.hcl and registry.hcl sit outside heredocs: I read backup-s3.hcl, where the edited comment is above `args = [<<-EOT`. A comment outside a heredoc does not change the parsed job, which matches the builder's plan showing no diff for backup_s3. The two lines kept on purpose (embark config.toml:19, machine_roles.tf:113) are the only ones that still say "loki", and they match the plan.
- r1. The tests check for resource names, loki.hcl, loki_data, the bucket and writer, the role, the credential set and the firewall entry. Each would fail if the item came back. Weakness noted in f2.
- r2. test_alloy.py pins every forward exactly: the journal source, the file source to enrich, enrich to the process, and the process to otelcol. It also pins discovery.file and the nomad-allocs task. test_loki_removed checks that no loki.write block, no loki.write forward and no old push URL remain.
- r3. I ran the test's own scan in a script and listed every line it lets through. All of them are past tense, history, or the two kept lines. I found no stale present-tense claim in docs/ or .okf/.
- r4. The drawio has 0 loki mentions. I viewed the PNG: no Loki box. test_cluster_c4 passes.
- r5 (judgment). Pass. 0058 is status: draft. It states that Loki's 30 days of logs were deleted on the operator's word of 2026-12-11, and it is listed in the decisions index. The summary now says OpenObserve is the only trace and log store. Both how-tos are renamed and rewritten (Prometheus only, and OpenObserve SQL on the nomad stream). No link to the old names remains outside decisions and log.md. The cited OpenObserve URL matches other docs. Main's highest ADR is 0057, so 0058 does not clash.
- r6 (judgment). Pass, on the builder's evidence plus my own read-only checks. `nomad job status loki` shows dead (stopped). Alloy's latest deployment is successful and its 5 allocs are running. `nomad job inspect alloy` has 0 loki.write. No loki host volume exists. The Consul catalog has no loki service. `vault kv list secret/default/loki` finds nothing. I could not check the ufw rules, the bucket or the OpenObserve stream counts. For those I rely on the reported figures: 16,487 objects and 1.30 GiB, 27 to 22 rules, and lines from all 5 hosts. The targeted-plan contents also come from the builder's report.

## Findings

- f1 (docs, not blocking). The Risks section of ADR 0058 says "its `nomad` and `journald` streams". The OpenObserve stream is `journal` (`"stream-name" = "journal"` in alloy.hcl). The plan and eval use the same loose name, but the record is the durable claim. Rename it to `journal`.
- f2 (test-strength, not blocking). PAST_TENSE lets through any line that contains until, had, ran and similar words anywhere in it, so a stale present-tense sentence that happens to hold one of them passes r3. Matching the tense word near the Loki mention, or keeping the contract's word list, would tighten it. Separately, test_firewall_no_loki_entry_or_ports reads only the applications services.tf, while r1 says "either root". The infrastructure root holds no such rule today. Every line the test currently lets through is correct, so this is about guarding against future regressions.

## Notes

The branch must be rebased onto main before landing, because main gained bifrost-local-provider after this branch's base.
