---
type: spike
title: Spike hermes-reads-aloud/3
description: How long does Siri's voice need for ten sentences of the long text, to tell whether spike 2 ended early?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T13:14:04+00:00'
slug: hermes-reads-aloud
n: 3
outcome_written: true
---

# Spike hermes-reads-aloud/3

How long does Siri's voice need for ten sentences of the long text, to tell whether spike 2 ended early?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/ratio-spike.sh
```

## Outcome

Ran the last ten sentences of the long text in the same way. The speaker's times above give Siri's pace: about 37 seconds for ten sentences, where `say` needs 42. Ninety sentences then need about 330 seconds, and spike 2 spoke for 339. The numbers spoken aloud in the sentences differ in length, so this is an estimate.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/ratio-spike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/ratio-spike.sh`, which the command used
