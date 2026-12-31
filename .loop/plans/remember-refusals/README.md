---
type: plan
title: 'Plan: remember-refusals'
description: "The diagnostician's remember tool stops refusing jobs and nodes that exist, and says its limits before the model breaks them."
slug: remember-refusals
tags:
- plan
epic: null
depends_on: []
priority: 0
schema_version: '2.0'
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:20:55+00:00'
---

# remember-refusals

Relayed from: none

## Intent

The diagnostician saves what it confirmed with the tool `remember`. In the week to 2026-12-31 the
tool refused 67 of its 108 calls, and 6 of 31 sessions that tried saved nothing. Each refusal costs a
model turn, and a session may run out of patience before the fact is saved. The refusals, read from
the traces:

| Refused because | Calls |
|---|---|
| "no recent logs from" the job or node | 30 |
| the text is over 600 characters | 16 |
| the text repeats log text | 12 |
| three facts are saved already | 4 |
| a field is missing | 3 |
| a standing fact says the same | 2 |

**Jobs and nodes that exist.** `Known` in
`applications/cluster-maintainer/internal/diagnostician/tools.go` only looks for a log line under the
exact name in the last three days. Nomad names a periodic run `backup-postgres/periodic-<id>`, so the
name `backup-postgres` has no lines. `ov-dash` runs but logs nothing. The board `orange-pi-rv2`
ships no logs at all, and `cluster_maintainer` is a name in the metrics. At least 29 of the 30 were
right: `cluster-diagnostician`, once, is neither a job nor a metric.

`Known` gets two more places to look. For a job it first asks Nomad's job list, where Nomad is
configured, for that exact name. It never reads the job itself, whose spec holds templates. Then
come the logs, as today, then the metric `up`: by `job` for a job, and by `instance` within the job
`node` for a node. A place that does not answer does not decide. Only when nothing knows the name
and at least one place answered is it refused, and the refusal says where it looked. When none
answered, the error says so, as today.

What a lookup finds must not count as text the model was shown. An error that reaches the model still
does. Today `Known` searches through `searchLogs`,
which adds the line it finds to what the copy check compares with, though the model never saw it.
The name goes into the metrics query as a quoted string, so it cannot change the query.

**Limits the model cannot see.** The 600 characters, the 1000 for evidence, the three facts per task
and the rule on copied words are in the code and not in the tool's description. They go in the
descriptions of the fields and the tool. A refusal names the field and its length. The code counts
bytes where the text says characters, so it now counts characters.

**One problem at a time.** One session was refused three times for copied text, then for a name. The
checks run one after another and stop at the first. The checks on the input now all run, and one
refusal lists everything that is wrong.

Both outcomes stay in one ticket: they change the same function, `remember`, and the second decides
how the first one's refusals are reported.

What does not change: the limits themselves, the check on secrets, the check on copied text, and a
typo in a name is still refused.

It works when the tests hold the cases above, and when, a week after the deploy, no refusal in the
traces names a job or node that exists.

## Problems

- P1: remember refuses facts about jobs and nodes that exist, because it looks only for recent log lines under the exact name.
- P2: The model learns the limits of remember only by breaking them, one refusal at a time.

## Goals

- G1: A confirmed fact about something real is saved at the first or second try.

## Outcomes

### O1: remember accepts periodic jobs, quiet jobs and the board outside Nomad, and still refuses a name nothing knows
- kind: behaviour
- goal: G1
- fixes: P1
- needs: none
- touches: `applications/cluster-maintainer/internal/diagnostician/tools.go`, `applications/cluster-maintainer/internal/diagnostician/memory.go`, `applications/cluster-maintainer/internal/diagnostician/diagnostician_test.go`, `applications/cluster-maintainer/internal/diagnostician/openobserve_test.go`
- checked by: Go tests with a fake Nomad and OpenObserve for each kind of name, a typo, and a source that is down
- seen by: calling code

### O2: The tool's description states every limit, and one refusal lists everything wrong with the input
- kind: behaviour
- goal: G1
- fixes: P2
- needs: none
- touches: `applications/cluster-maintainer/internal/diagnostician/memory.go`, `applications/cluster-maintainer/internal/diagnostician/memory_test.go`
- checked by: Go tests on the description and on an input that breaks several rules at once
- seen by: calling code

## Could invalidate this plan

- none
