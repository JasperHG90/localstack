---
type: eval
title: 'Eval: alloy-persistent-journal'
description: 'Definition of done for alloy-persistent-journal: 4 row(s).'
tags:
- eval
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-12T10:26:10+00:00'
slug: alloy-persistent-journal
signoff:
  signer: delegated:jasperginn@gmail.com/claude-opus-5.5
  hash: 4c01c229da8822450604a08139eb907e7c05ea6f5a552c904a2a06e172531c64
  at: '2026-12-12T10:26:10+00:00'
verified: null
---

Rows: rows.json; the fields each row takes: loopctl schema eval-rows.

- r1: O1: in alloy.hcl, loki.source.journal "journal" sets no path, so Alloy reads both /run/log/journal and /var/log/journal; it keeps max_age = "1h" and its component label, and the job still mounts /var/log, /run/log/journal and /etc/machine-id read-only
  Fails when: the journal source sets a path, max_age is not 1h, the component is renamed, or one of the three read-only mounts is missing
- r2: O1: the alloy task reserves 192 MB and 180 MHz with GOMEMLIMIT=163MiB; the nomad-allocs sidecar keeps 20 MB and 20 MHz; neither has memory_max
  Fails when: Alloy's memory is not 192, GOMEMLIMIT is not 163MiB, either CPU or the sidecar's memory changes, or memory_max appears
- r3: O1: .okf/components/observability-pipeline.md states that Alloy reads the persistent journal and runs under 192 MB with GOMEMLIMIT=163MiB; every gate passes
  Fails when: the page still says 108 MB or 92MiB, omits /var/log/journal, or just pre_commit, the cli tests or kmctl check fails
- r4 (judgment): Live, around the infrastructure apply from main with a saved plan targeting nomad_job.alloy: before it, OpenObserve is up and the plan changes only nomad_job.alloy; after it, OpenObserve's journal stream holds fresh lines from all five hostnames, none older than one hour before the apply and none duplicated by the replay; Alloy's memory stays under its 192 MB limit on every node with no OOM kill
  Fails when: the plan touches any other resource, a hostname has no fresh journal lines, a line older than an hour before the apply arrives, the replay duplicates lines, or an Alloy allocation is OOM-killed or reaches its limit on any node
