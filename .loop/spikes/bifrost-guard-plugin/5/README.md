---
type: spike
title: Spike bifrost-guard-plugin/5
description: Which patterns mask a secret after an escaped newline or any other separator in JSON held as a string, and change nothing else?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T18:49:06+00:00'
slug: bifrost-guard-plugin
n: 5
outcome_written: true
---

# Spike bifrost-guard-plugin/5

Which patterns mask a secret after an escaped newline or any other separator in JSON held as a string, and change nothing else?

The command exited 0:

```
PYTHONDONTWRITEBYTECODE=1 python3 /tmp/claude-1000/s/970455183487/scratchpad/lines/lines.py
```

## Outcome

Use the twelve expressions in `files/patterns.json`. They replace the set in spike 3, which missed a key right after an escaped newline or tab: in JSON text that is a backslash and a letter, so the leading `\b` found no word boundary.

- On the real image, each format was placed after twelve separators (among them space, newline, tab, return, quote, backslash, an ANSI escape and a non-ASCII dash), in tool arguments, in JSON tool output and in a message, on chat completions and responses. The new set left no secret in 1,152 texts, broke no JSON and changed no other text. The old set leaked in 216 combinations.
- The fix drops the leading `\b` and consumes nothing before the secret. Matching the escape instead would break JSON when the text holds an escaped backslash before the `n`.
- Without `\b`, two patterns had to be tighter. The `sk-` one now needs the fixed parts of real Anthropic, OpenRouter and OpenAI keys, so names such as `task-or-...` pass. Telegram takes exactly eight digits, so it cannot eat the digits of a `\u` escape. One or two digits of the bot id stay visible.
- Thirteen near misses and the data of an inline image were left alone.
- Confirmed gaps: `reasoning_content`, `reasoning` and tool descriptions pass unmasked.

Not covered: Anthropic messages, where the gateway reads parsed strings (spike 1). A BSN on the line after its label still passes in JSON text. The key shapes come from general knowledge of the formats, and no real key was tried.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/lines.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/lines/lines.py`, which the command used
- `files/base.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/lines/base.py`, which the command used
- `files/upstream.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/lines/upstream.py`, which the command used
- `files/patterns.json`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/lines/patterns.json`, which the command used
