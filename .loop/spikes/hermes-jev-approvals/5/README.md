---
type: spike
title: Spike hermes-jev-approvals/5
description: Which setting stops Hermes 1.1.2 from asking its chat model about a risky command when the decision endpoint of jev-approvals fails, so that the operator is asked?
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T19:56:28+00:00'
slug: hermes-jev-approvals
n: 5
outcome_written: true
---

# Spike hermes-jev-approvals/5

Which setting stops Hermes 1.1.2 from asking its chat model about a risky command when the decision endpoint of jev-approvals fails, so that the operator is asked?

The command exited 0:

```
unshare -rnm sh -c 'D=/tmp/claude-1000/s/423458436875/scratchpad; V=/tmp/claude-1000/s/726457985712/scratchpad/spike-r1; ip link set lo up && mount --bind $D/jev-spike-hermes/drive/hosts /etc/hosts && mount --bind $V $V && mount -o remount,ro,bind $V && cd / && python3 -I $D/jev-spike-hermes/drive/r3.py $V/venv/bin/python $D/plugins/hermes-jev-approvals/plugin $D/jev-spike-hermes/drive chain chain0 chain10 hook'
```

## Outcome

Settings alone stop the fallback that spike 4 found. This settles R3 when the plan adds them. Same setup as spike 4, each case called twice in one process, so that a fallback which Hermes sets aside after a failure would show.

What stops it is one entry in `auxiliary.approval.fallback_chain` that can never answer: `{provider: "typesafe-jev", model: "ask-the-operator", base_url: "http://nowhere.invalid"}`. The plugin refuses a URL without HTTPS before it opens a connection. Hermes takes that error as final, so it never gets to the chat model.

- **With the entry and `auxiliary.transient_retries: 0`:** a refused connection, no DNS name, 503, 429, 403, 404, a hang and a 200 without answers all gave "escalate", both times, and the chat model got no request. Longest wait 26 s.
- **With the entry alone** (refused connection and hang only): also "escalate", but the hang took 80 s. The retry setting changes the wait, and it holds for all of Hermes's side tasks, not only approvals.
- **With `auxiliary.approval.timeout: 10` as well:** the hang took 11 s.
- **Another way:** a plugin of a few lines with the hook `transform_api_error_classification` that returns `should_fallback: False` for `typesafe-jev`. It gave the same answers in the same time without the retry setting, and says plainly what it does.
- A good answer from the endpoint still gave "approve" in all four.

Limits: the entry leans on how Hermes 1.1.2 and this plugin version treat that error, so a test has to guard it on updates. An endpoint that sends its answer byte by byte can still take longer than the time limit (spike 4).

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/r3.py`: a copy of `/tmp/claude-1000/s/423458436875/scratchpad/jev-spike-hermes/drive/r3.py`, which the command used
