---
type: verdict
title: 'Verdict: alloy-persistent-journal plan-reviewer round 1'
description: 'plan-reviewer verdict for round 1 of alloy-persistent-journal: pass.'
tags:
- verdict
- plan
generated:
  by: claude-opus/5.5
  at: '2026-12-12T10:25:48+00:00'
slug: alloy-persistent-journal
pass: plan-reviewer
round: 1
body_schema: verdict/1
---

## Summary

No open risk could break this plan. Dropping `path` is backed by two live runs on radxa-dragon-q6a, which read the whole persistent hour through the job's image with no path. The memory raise to 192 MB with GOMEMLIMIT=163MiB holds the normal first start with room to spare. The OpenObserve-down case is close to the limit, and the apply handles it by checking OpenObserve first and reading every node's memory and OOM counter afterwards. Problems, Goals and Outcomes match the prose.

## Checked

- R1 against spike 1 (stdout and README). It ran with no path, no cursor, max_age 1h and the exporter unreachable. It read 100,858 lines against 93,072 expected, peaked at 156 MiB anon under the 183 MiB cgroup limit, and had oom_kill 0. That is the journal leg alone, so the plan rightly treats the down case as unsafe with the other legs added and makes the OpenObserve-up check part of the apply.
- R1 against spike 2. With a sink answering 200 it peaked at 63 MiB and the queue drained. 63 plus live Alloy's 84 MiB is 147 MiB. That overcounts the runtime base, which is in both figures, and it still fits under 183 MiB. Flooding: about 48 batches of 2,000 lines, well below the 631k-line replay OpenObserve took in an earlier spike.
- The spikes show that Alloy v1.19.2 with no `path` reads `/var/log/journal` through the existing `/var/log:/var/log:ro` and `/etc/machine-id` mounts in this image. So the claim that no mounts change has been run, not just asserted.
- Placement: the operator's figures give at least 328 MB free per node (orangepi4a), against an 84 MB raise. The dry-run plan at 192 MB had no failed placements.
- `deployments/infrastructure/services/alloy.hcl`: the source block, the env GOMEMLIMIT, the resources block and its comment are all in the one touched file. `cli/tests/test_alloy.py` pins memory (108, 20) and GOMEMLIMIT 92MiB at lines 669 and 682, so those tests change with the plan. The file is in `touches`.
- Cold starts after the change, such as a cluster-wide reboot: the saved cursor is recent and the journal after a reboot is short, so the replay is small. A large replay happens only on the first start with no cursor, which is the case the spikes measured.
- 2.0 facts: one problem (P1), one goal, and one behaviour outcome. O1 covers the source change and the memory raise it needs. The raise cannot ship as a behaviour by itself. `touches` covers alloy.hcl, the test file and the observability-pipeline page.

## Findings

None.

## Notes

The claim that the cursor is keyed by component name, not by path, rests on reading Alloy's source and was not run. If it is wrong, jetson-orin-nano and orangepi4a re-ship their last hour once. That would fail O1's no-duplicates check, but it would not break the approach, and the live check after the apply will show it. Steady state on radxa during a 15-minute OpenObserve outage queues about 23k journal lines. Spike 1's rate of about 1.25 KiB per line puts that near 30 MiB, which fits under the new limit.
