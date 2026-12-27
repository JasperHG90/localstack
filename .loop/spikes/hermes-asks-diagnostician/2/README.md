---
type: spike
title: Spike hermes-asks-diagnostician/2
description: Does the lab's Hermes image load a plugin tool from its config folder, offer it to the model, and run it?
tags:
- spike
generated:
  by: process:loopctl/4.0.0
  at: '2026-12-27T06:01:51+00:00'
slug: hermes-asks-diagnostician
n: 2
outcome_written: true
---

# Spike hermes-asks-diagnostician/2

Does the lab's Hermes image load a plugin tool from its config folder, offer it to the model, and run it?

The command exited 0:

```
/tmp/claude-1000/s/852205602085/scratchpad/a2a-rec/run2.sh /tmp/claude-1000/s/852205602085/scratchpad/ask-spike/home
```

## Outcome

The image the lab runs (0.23.4-3), offline, with the lab's config.yaml, the plugin as it ships and a made-up gateway inside the container.

- The plugin loads from $HERMES_HOME/plugins once `plugins.enabled` names it, and its toolset is on for telegram, email, a2a and cron. No `a2a_*` tool shows on any of them.
- Hermes keeps plugin tools behind `tool_search`: `ask_diagnostician` is listed by name in that tool's description, and a search on "a2a cluster maintainer agent", the words Hermes tried live, finds it.
- A question arrives at /a2a/cluster-diagnostician and the answer comes back. A 503 comes back as a readable error.
- `timeouts.tools` sets both limits to 600 seconds.

Left out: Telegram itself and the real gateway, which row r4 checks after the deploy. Settles the plan's risk.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/run2.sh`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/a2a-rec/run2.sh`, which the command used
- `files/check.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/a2a-rec/check.py`, which the command used
- `files/check2.py`: a copy of `/tmp/claude-1000/s/852205602085/scratchpad/a2a-rec/check2.py`, which the command used
