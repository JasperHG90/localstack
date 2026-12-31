---
type: spike
title: Spike shortcuts-take-text/1
description: Does public.plain-text run where public.utf8-plain-text crashes Apple's shortcuts program, with the same UTF-8 output?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T11:31:18+00:00'
slug: shortcuts-take-text
n: 1
outcome_written: true
---

# Spike shortcuts-take-text/1

Does public.plain-text run where public.utf8-plain-text crashes Apple's shortcuts program, with the same UTF-8 output?

The command exited 0:

```
/tmp/claude-1000/s/239563633393/scratchpad/text-spike.sh
```

## Outcome

It settles R1. On macOS 26.7.5 `public.utf8-plain-text` ended with a bus error (exit 138) in both runs, printed nothing and left no output file. `public.plain-text` ended with 0 in all three runs, and its output was byte for byte the input, with accents, an emoji and a line break in UTF-8. A run without text gives no output, so nothing was converted and nothing crashed: that is why Hermes saw it work without text.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/text-spike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/text-spike.sh`, which the command used
