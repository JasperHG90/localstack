---
type: spike
title: Spike bifrost-guard-plugin/7
description: Do the patterns also mask Google's new keys, AWS secret keys and Slack app tokens, after any separator, and change nothing else?
tags:
- spike
generated:
  by: process:loopctl/3.1.1
  at: '2026-12-17T19:02:18+00:00'
slug: bifrost-guard-plugin
n: 7
outcome_written: true
---

# Spike bifrost-guard-plugin/7

Do the patterns also mask Google's new keys, AWS secret keys and Slack app tokens, after any separator, and change nothing else?

The command exited 0:

```
PYTHONDONTWRITEBYTECODE=1 python3 /tmp/claude-1000/s/970455183487/scratchpad/vendors/lines.py
```

## Outcome

Use the twelve expressions in `files/patterns.json`. They replace the set in spike 5, which missed three secrets of vendors the plan names: Google's new Gemini keys, an AWS secret access key, and Slack app tokens.

- The run is spike 5's, with those values added. The new set left no secret in 1,512 texts, broke no JSON and changed no other text. Spike 5's set leaked all three.
- Google: the docs say keys made in AI Studio since 28 May 2026 are a new kind, but give no format. The `AQ.` prefix and the length of 53 come from posts on Google's developer forum. The pattern takes `AQ.` and 40 or more characters.
- AWS: a secret key has no prefix, so the pattern needs the label `secret_access_key`, in any case and with or without underscores, then 40 characters. The label is masked with the key, and a leading `AWS_` stays visible. Like the BSN, it passes in a JSON field of its own, because a match may not cross a quote. That follows from the pattern and was not run.
- Near misses with a shell variable, a Terraform reference and a `vault kv get` after the label were left alone.

In this repository's tracked files the labeled AWS pattern matched twice, both 40-character keys in the files of old SeaweedFS and OpenViking spikes.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/lines.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/vendors/lines.py`, which the command used
- `files/base.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/vendors/base.py`, which the command used
- `files/upstream.py`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/vendors/upstream.py`, which the command used
- `files/patterns.json`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/vendors/patterns.json`, which the command used
- `files/spike5.json`: a copy of `/tmp/claude-1000/s/970455183487/scratchpad/vendors/spike5.json`, which the command used
