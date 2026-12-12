---
type: verdict
title: 'Verdict: alloy-persistent-journal reviewer round 1'
description: 'reviewer verdict for round 1 of alloy-persistent-journal: fix.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.5
  at: '2026-12-12T10:39:21+00:00'
slug: alloy-persistent-journal
pass: reviewer
round: 1
body_schema: verdict/1
---

## Summary

The change does what the plan asks. It drops `path` from `loki.source.journal "journal"`, keeps `max_age = "1h"` and the component label, keeps the three read-only mounts, and raises Alloy to 192 MB with `GOMEMLIMIT=163MiB`. The sidecar stays at 20 MB and 20 MHz. The tests pin each of these. Two knowledge pages still give Alloy's old reservation as a present-tense fact, and one of them contradicts the paragraph this change edited. Both are plain doc fixes, so the verdict is fix.

## Checked

- I ran `gate_stamp alloy-persistent-journal` myself and it came back green. pre_commit and cli_tests passed. r1 passed with 9 tests, r2 with 9, and r3 with 1798 plus `kmctl check`.
- I read the full diff and the jobspec around both edits. The `path` line is gone and nothing else in the journal block changed. Because `relabel_rules`, `labels` and `forward_to` are unchanged, the cursor key (the component name) stays the same. Re-registering the job is expected, since the job changes anyway.
- r1: `-k journal` selects `test_journal_source_sets_no_path_so_it_reads_both_dirs`, which fails on any `path =` line in the journal block (`labels` cannot match because of the `^\s*path` anchor). It also selects `test_journal_source_keeps_its_component_label` (findall must equal `["journal"]`), `test_journal_dirs_and_machine_id_are_mounted_read_only`, which checks all three `:ro` mounts in the alloy task's config, and the existing `test_openobserve_journal_age_is_one_hour`. Each `fails_when` clause has an assertion behind it.
- r2: `test_nomad_allocs_task_resources_come_out_of_alloys` asserts (192, 20) for memory and (180, 20) for CPU. `_memory` asserts that `memory_max` is absent from each resources block. The GOMEMLIMIT test asserts `163MiB`. This covers the row.
- r3: the page names `/var/log/journal` and `163MiB`, and no `92MiB` is left. The gates passed.
- r4 (judgment): the change sets it up. Spike 1 ran with the jobspec's exact mounts (`/var/log`, `/run/log/journal`, `/etc/machine-id`, all read-only) and no `path`, and it read the persistent journal on radxa. That shows the mounts are enough. Spike 2 gives the 63 MiB peak with OpenObserve up, and the jobspec comment and the page cite it. The "check OpenObserve is up first" step and the duplicate and OOM checks belong to the live apply, not to code. On jetson-orin-nano and orangepi4a, `/var/log/journal` is absent or empty and their cursor key is unchanged, so they should not replay.
- Consistency: I grepped `.okf/` and `docs/` for 108, 92MiB, 128 MB and Alloy memory. I found the two stale statements below. The dated measurements of 2026-12-09 in the host metrics trap are history and I left them. The jobspec comments follow minimal-comments: each records a constraint or a measurement.

## Findings

- f1 (docs, not blocking): `.okf/components/observability-pipeline.md:255` says the port reasoning "sets Alloy's reservation to 128 MB with `memory_max = 256`". The jobspec has 192 MB and no `memory_max`, and the paragraph this change rewrote on the same page says 192 MB. The text was already stale at 108 MB, but this change touched Alloy's memory on this page and left the contradiction in place. Under the pre-existing-issues rule, fix it now.
- f2 (docs, not blocking): `.okf/nodes/orangepi4a.md:145` says "Alloy now reserves 128 MB". It is 192 MB after this change. orangepi4a is the node an operator checks before raising a system job's memory, so the page should give the current figure.

## Notes

The jobspec comment says GOMEMLIMIT sits "at about 85%" of the limit. 163 MiB is 85% of 192 MiB but 89% of the 192 MB (183 MiB) cap. The old 92 MiB of 108 MB had the same 89% ratio, so the margin is consistent with before. I am not raising it as a finding.
