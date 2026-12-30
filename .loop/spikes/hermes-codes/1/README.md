---
type: spike
title: Spike hermes-codes/1
description: Can git push through a plain HTTP proxy on the Mac's loopback that adds Hermes's GitHub App token and refuses every ref outside hermes/?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-30T18:23:00+00:00'
slug: hermes-codes
n: 1
outcome_written: true
---

# Spike hermes-codes/1

Can git push through a plain HTTP proxy on the Mac's loopback that adds Hermes's GitHub App token and refuses every ref outside hermes/?

The command exited 0:

```
bash /tmp/claude-1000/s/239563633393/scratchpad/pushspike.sh
```

## Outcome

Yes. It settles R1. On the MacBook, with Hermes's live App token held by the proxy and none given to git:

- a new branch under `hermes/`, a 3 MB push and two deletes went through to GitHub;
- `main`, `main` together with an allowed branch, a tag, and a repository of another owner were refused, and so was a fetch through the proxy;
- no test branch was left behind.

The push came from a shallow clone, so the proxy has to accept `shallow` lines before the ref commands. An earlier version refused them.

Not tested here: the way from the sandbox to the Mac's loopback (port 1936 is still closed in the VM's firewall), and a private repository of the operator, which the proxy is written to refuse.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/pushspike.sh`: a copy of `/tmp/claude-1000/s/239563633393/scratchpad/pushspike.sh`, which the command used
- `files/git_push_proxy.py`: a copy of `/home/vscode/workspace.worktrees/bigger-sandbox/deployments/applications/services/hermes/git_push_proxy.py`, which the command used
