---
type: spike
title: Spike hermes-runs-the-loop/4
description: 'Which Hermes 1.1.2 settings end an MCP question or a long gate_stamp: does timeouts.tools.sequential_call cut off a wait that mcp_servers.loopctl.timeout allows, and does agent.clarify_timeout hold?'
tags:
- spike
generated:
  by: process:loopctl/4.4.1
  at: '2027-01-01T20:11:22+00:00'
slug: hermes-runs-the-loop
n: 4
outcome_written: true
---

# Spike hermes-runs-the-loop/4

Which Hermes 1.1.2 settings end an MCP question or a long gate_stamp: does timeouts.tools.sequential_call cut off a wait that mcp_servers.loopctl.timeout allows, and does agent.clarify_timeout hold?

The command exited 0:

```
/var/tmp/spike-r2.ScMJBi/venv/bin/python /tmp/claude-1000/s/133574640528/scratchpad/spike-r2/how_long.py
```

## Outcome

`timeouts.tools.sequential_call: 960` does not cut off a longer question or gate run, as long as `mcp_servers.loopctl.timeout` is set: Hermes uses the larger of the two. This adds to spike 3 for risk 2. Measured with short values: under a limit of 3 seconds and a server `timeout` of 60, a Yes after 8 seconds counted and a gate run of 8 seconds ended well. Without the server's `timeout`, both were cut at 3 seconds.

- **Keys needed:** `mcp_servers.loopctl.timeout: 7200` and `elicitation.timeout: 7000`, as the docs have them, and `agent.clarify_timeout` for a wait longer than its default of 90 seconds. The shortest one ends the question. `elicitation.timeout` ended it 5 seconds late, as a no.
- **Keep `timeout` above the question's wait.** When it ends first, the model is told the outcome is unknown. The late Yes then approved nothing.
- **`agent.clarify_timeout: 3600` stays** in a file without `_config_version`, as ours. In a file of version 52, Hermes's own update changes it to 90.
- **Waiting counts as activity:** with `agent.gateway_timeout` at 35 seconds, a Yes after 45 seconds still counted.
- **One question holds up every other call to the server,** from any chat or job, until it is answered or ends. So an hour's wait can stall a scheduled job for an hour.

Limits: short values, not 960 or 7200 seconds. A stub stood in for loopctl, without ssh. Parallel calls in one turn were not tried.

## Files

- `run.json`: the command, when it ran, its exit, the commit and tree it ran on, and where its output went
- `stdout.txt`: its standard output
- `stderr.txt`: its standard error
- `files/how_long.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r2/how_long.py`, which the command used
- `files/rig.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r2/rig.py`, which the command used
- `files/asking_server.py`: a copy of `/tmp/claude-1000/s/133574640528/scratchpad/spike-r2/asking_server.py`, which the command used
