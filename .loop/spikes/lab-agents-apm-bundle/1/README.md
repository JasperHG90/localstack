---
type: spike
title: Spike lab-agents-apm-bundle/1
description: Does apm-cli 0.39.3 install a local package's skill folder, script included, for the claude and the opencode target?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:48:31+00:00'
slug: lab-agents-apm-bundle
n: 1
outcome_written: true
---

# Spike lab-agents-apm-bundle/1

Does apm-cli 0.39.3 install a local package's skill folder, script included, for the claude and the opencode target?

The command exited 0:

```
/tmp/claude-1000/s/599018174049/scratchpad/spike_apm.sh
```

## Outcome

Settles the risk. From a local path, apm-cli 0.39.3 writes SKILL.md and the script to `.claude/skills/` for the target claude and to `.agents/skills/` for the target opencode. opencode's docs list `.agents/skills` as a folder it reads. A second install with `--frozen` passes too. opencode itself was not run.

Seen by hand, not in this run: a global install for opencode writes to `~/.config/opencode/skills/`, and one for claude writes to `$CLAUDE_CONFIG_DIR/skills/`, even when HOME points elsewhere. A test that installs globally must set CLAUDE_CONFIG_DIR too, or stay at project scope.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/spike_apm.sh`: a copy of `/tmp/claude-1000/s/599018174049/scratchpad/spike_apm.sh`, which the command used
