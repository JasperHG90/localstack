---
type: verdict
title: 'Verdict: hermes-has-kmctl reviewer round 2'
description: 'reviewer verdict for round 2 of hermes-has-kmctl: pass.'
tags:
- verdict
- review
generated:
  by: claude-opus/5.6
  at: '2027-01-02T02:26:24+00:00'
slug: hermes-has-kmctl
pass: reviewer
round: 2
body_schema: verdict/1
---

## Summary

f1 is fixed. The reworded bullet agrees with kmctl 1.5.0's behavior, and nothing else is open.

## Checked

- **The bullet, read** against kmctl 1.5.0's `pin.py` and my round 1 run. The command hands over to the pinned release. `kmctl briefing` stays 1.5.0 until uv has the pinned one cached. The tools, started in `/opt/data`, are always 1.5.0. This repository pins 1.2.0, so "as this repository does" is right.
- **Scope, read.** Against HEAD, the line counts per file match round 1 except for `.okf/components/hermes.md`, which has one line more.
- **Gates.** Not rerun in this narrow round. The coordinator reports a green stamp, and I did not check it.

## Findings

- **f1**: resolved in `.okf/components/hermes.md`, in the bullet "A clone that pins another release".
