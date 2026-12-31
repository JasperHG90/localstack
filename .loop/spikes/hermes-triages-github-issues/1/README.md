---
type: spike
title: Spike hermes-triages-github-issues/1
description: Can a webhook route in Hermes 1.1.2 take only GitHub issues events with the wanted action, label and sender, refuse a wrong signature, limit the run's toolsets, and not run a replay twice?
tags:
- spike
generated:
  by: process:loopctl/4.1.0
  at: '2026-12-31T09:39:48+00:00'
slug: hermes-triages-github-issues
n: 1
outcome_written: true
---

# Spike hermes-triages-github-issues/1

Can a webhook route in Hermes 1.1.2 take only GitHub issues events with the wanted action, label and sender, refuse a wrong signature, limit the run's toolsets, and not run a replay twice?

The command exited 0:

```
uv run python /tmp/claude-1000/s/726457985712/scratchpad/spike-r3/drive_r3.py
```

## Outcome

Settles R3: the risk does not hold. Hermes v1.1.2 from source (d8778557d325), offline, with its real webhook adapter over HTTP, gateway runner, ledger, agent loop, and plugin and MCP loading. The model, the MCP servers and the GitHub events were made up.

- **Filters and signature.** Only `issues` with action `labeled`, label `Hermes` and the operator as sender started a run (202). Eleven other events got 200 `ignored`. A missing, wrong, SHA-1 or other-scheme signature, a changed body, and another route's secret all got the 404 of an unknown route. Filters compare exact text: the label `hermes` and a lower-case handle are ignored. GitHub does not sign the event name: a signed `pull_request` body with its header changed to `issues` ran. A fourth filter, `issue.number` exists, stops that.
- **Toolsets.** `toolsets: [github]` cut the offered tools from 16 to 7, and calls to `terminal` and the `mac` server did not run. It does not make the run read-only: the write tool of the `github` server stayed, and so did our plugin's `ask_diagnostician`, even with `toolsets: []`. `known_plugin_toolsets.webhook: [diagnostician]` removed the plugin's tool from routes that do not name it.
- **Replay.** The same body gave 200 `duplicate` and no run, also with a new delivery id, and after a restart with the clock 1 hour and 8 days ahead. The one-hour window holds only for routes such as `deliver_only`, which did deliver again. A label put back ran again when `updated_at` differed by a second, and not when the body was the same to the byte.
- **Limits.** An issue body of 65,536 characters fits the 1 MiB cap (787,006 bytes at worst here), and all of it went into the prompt through `{issue.body}`. Over the cap gives 413. Ignored events count towards the 30 a minute per route: after 30 of them the wanted one got 429. Badly signed requests do not count.

Not covered: real GitHub events. The payloads follow GitHub's shape from memory, and that GitHub changes `updated_at` on a label change is assumed. The ledger kept its rows because `sessions.auto_prune` is false, as in the lab.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/drive_r3.py`: a copy of `/tmp/claude-1000/s/726457985712/scratchpad/spike-r3/drive_r3.py`, which the command used
